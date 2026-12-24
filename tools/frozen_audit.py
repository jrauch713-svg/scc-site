#!/usr/bin/env python3
"""Frozen, read-only audit of the live site (plan L-20261222-1146-add Part 4b; Orbit TASK L-20261223-1831-30f).

usage (repo root): python3 -I tools/frozen_audit.py --freeze [--ref origin/main] [--nap PATH] [--site URL]

--freeze is required and means: compare against the ref exactly as it is on disk (this never runs git fetch, so the
caller decides when the ref moves) and change nothing (no file writes; the report goes to stdout as JSON). Checks:
  live_equals_ref   every page, llms.txt, sitemap.xml, robots.txt and 404.html live equals the ref, byte for byte,
                    and the short addresses (/services, /pricing, ...) serve their page
  not_found         a missing address (flat and nested) answers 404 with the branded page, not S3 XML
  profile_links     every sameAs profile in the home page's structured data is a link on every live page and in
                    llms.txt
  nap               the phone, text link and email in nap.json are on every live page
  prices            each approved load price and the muscle-only rate from nap.json are on the live pricing page and
                    in llms.txt, the deposit names its USD amount, and no other dollar amount appears
  forbidden_claims  none of nap.json's forbidden claims appear (llms.txt's own "don't state" line excepted)
Exit 0 when every check passes, 1 otherwise, 2 on bad arguments.
"""
import argparse, json, re, secrets, subprocess, sys, urllib.error, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = "https://thespringcleaningcrew.com"
NAP = Path.home() / "work" / "scc-seo" / "nap.json"
PAGES = ["index.html", "services.html", "pricing.html", "about.html", "contact.html", "privacy.html"]
FILES = PAGES + ["llms.txt", "sitemap.xml", "robots.txt", "404.html"]
SHORT = ["services", "pricing", "about", "contact", "privacy"]
TEXT = PAGES + ["llms.txt"]
EXTRA_OK = {25}     # the per-item handling fee for special items (nap.json approved_prices.special_items)


def http_fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "scc-frozen-audit/1"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def git_show(ref, path):
    return subprocess.run(["git", "-C", str(ROOT), "show", f"{ref}:{path}"], capture_output=True, check=True,
                          timeout=30).stdout


def _check(name, problems):
    return {"check": name, "ok": not problems, "problems": problems}


def _usd(text):
    return {int(x) for x in re.findall(r"\$(\d+)", text)}


def audit(*, fetch, show, nap, ref, site=SITE):
    live, checks = {}, []
    try:
        drift = []
        for path in FILES:
            status, body = fetch(f"{site}/{path}")
            live[path] = body
            if status != 200 or body != show(ref, path):
                drift.append(f"{path}: HTTP {status}" + ("" if status != 200 else ", differs from " + ref))
        for short in SHORT:
            status, body = fetch(f"{site}/{short}")
            if status != 200 or body != live.get(short + ".html"):
                drift.append(f"/{short}: HTTP {status}, does not serve {short}.html")
        checks.append(_check("live_equals_ref", drift))

        nf = []
        for path in (f"no-such-page-{secrets.token_hex(4)}", f"a/b/no-such-page-{secrets.token_hex(4)}"):
            status, body = fetch(f"{site}/{path}")
            text = body.decode("utf-8", "replace")
            if status != 404 or "AccessDenied" in text or 'href="/"' not in text or nap["business_name"] not in text:
                nf.append(f"/{path}: HTTP {status}, not the branded 404 page")
        checks.append(_check("not_found", nf))

        text = {p: live[p].decode("utf-8", "replace") for p in TEXT}
        ld = re.search(r'<script type="application/ld\+json">(.*?)</script>', text["index.html"], re.S)
        data = json.loads(ld.group(1)) if ld else {}
        nodes = [data, *data.get("@graph", [])] if isinstance(data, dict) else list(data)
        same_as = [u for n in nodes if isinstance(n, dict) for u in n.get("sameAs", [])]
        links = [f"no sameAs in the home page structured data"] if not same_as else []
        for url in same_as:
            for p in PAGES:
                if f'href="{url.replace("&", "&amp;")}"' not in text[p]:
                    links.append(f"{p}: no link to {url}")
            if url not in text["llms.txt"]:
                links.append(f"llms.txt: no {url}")
        checks.append(_check("profile_links", links))

        contact = []
        for p in PAGES:
            for need in (nap["phone_display"], f'sms:{nap["phone_e164"]}', nap["email"]):
                if need not in text[p]:
                    contact.append(f"{p}: missing {need}")
        checks.append(_check("nap", contact))

        prices, approved = [], nap["approved_prices"]
        loads = {k: int(re.search(r"\$(\d+)", approved[k]).group(1))
                 for k in ("a_few_items", "small_load", "half_load", "full_load")}
        for key, usd in loads.items():
            label = key.replace("_", " ").capitalize()
            if not re.search(rf"<span>{re.escape(label)}<small>[^<]*</small></span><b>From \${usd}</b>",
                             text["pricing.html"]):
                prices.append(f"pricing.html: {label} is not 'From ${usd}'")
            if f"{label.lower()} from ${usd}" not in text["llms.txt"]:
                prices.append(f"llms.txt: {label.lower()} is not from ${usd}")
        hourly = int(re.search(r"\$(\d+)", approved["muscle_only_help"]).group(1))
        deposit = int(re.search(r"(\d+)", approved["deposit"]).group(1))
        for p in ("pricing.html", "llms.txt"):
            if f"${hourly} an hour" not in text[p]:
                prices.append(f"{p}: muscle-only is not ${hourly} an hour")
            if f"${deposit} deposit" not in text[p]:
                prices.append(f"{p}: the deposit does not name ${deposit}")
        allowed = set(loads.values()) | {hourly, deposit} | EXTRA_OK
        for p in ("index.html", "services.html", "pricing.html", "llms.txt"):
            extra = _usd(text[p]) - allowed
            if extra:
                prices.append(f"{p}: dollar amounts nap.json does not approve: {sorted(extra)}")
        checks.append(_check("prices", prices))

        claims = []
        for p in TEXT:
            lines = [ln for ln in text[p].splitlines() if not re.search(r"don't state|none are claimed", ln, re.I)]
            for claim in nap.get("forbidden_claims", []):
                if re.search(r"(?<![\w-])" + re.escape(claim) + r"(?![\w-])", "\n".join(lines), re.I):
                    claims.append(f"{p}: '{claim}'")
        checks.append(_check("forbidden_claims", claims))
    except Exception as exc:    # noqa: BLE001 - a network or parse failure is a failed audit, never a pass
        checks.append(_check("audit_ran", [f"{type(exc).__name__}: {exc}"]))
    return {"ok": all(c["ok"] for c in checks) and bool(checks), "ref": ref, "site": site, "checks": checks}


def main(argv):
    p = argparse.ArgumentParser(prog="frozen_audit", description="Read-only audit of the live site.")
    p.add_argument("--freeze", action="store_true", help="required: audit against the ref as-is, change nothing")
    p.add_argument("--ref", default="origin/main")
    p.add_argument("--nap", default=str(NAP))
    p.add_argument("--site", default=SITE)
    args = p.parse_args(argv)
    if not args.freeze:
        print("refusing: pass --freeze (read-only audit against the ref as it is)", file=sys.stderr)
        return 2
    nap = json.loads(Path(args.nap).read_text(encoding="utf-8"))
    report = audit(fetch=http_fetch, show=git_show, nap=nap, ref=args.ref, site=args.site.rstrip("/"))
    print(json.dumps(report, indent=1))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
