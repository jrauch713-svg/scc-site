"""Build the site pages and sitemap.xml from src/. usage (repo root): python3 -I src/build.py [--check]

Each src/pages/<name>.html has header lines (title:, desc:), then a '---css' block and a '---main' block.
The output goes to <name>.html at the repo root; --check exits 1 if any built page or the sitemap differs from the
committed one. 404.html is built too but is kept out of search (noindex, no canonical) and out of the sitemap.
A page's sitemap date is the last commit that changed the built page (today while the built page differs from the
committed one), and never moves backwards (GEO audit 2026-12-19: the hand-set dates had gone stale).
"""
import datetime, html, re, subprocess, sys, urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
NAV = [("services.html", "Services"), ("pricing.html", "Pricing"), ("about.html", "About"), ("contact.html", "Contact")]
FOOT = [("/", "Home")] + NAV + [("privacy.html", "Privacy")]
FAVICON_SVG = ("<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'><rect width='64' height='64' rx='12' fill='#8B3A14'/>"
               "<path d='M10 44V30h7v-6h6v20h4V16h8v28h4V24h7v8h8v12z' fill='#F5E7DA'/>"
               "<rect x='8' y='47' width='48' height='7' rx='1' fill='#F6D27A'/></svg>")
FAVICON = '<link rel="icon" href="data:image/svg+xml,' + urllib.parse.quote(FAVICON_SVG, safe="=:/ '") + '">'
SITE = "https://thespringcleaningcrew.com/"
NOT_FOUND = "404.html"


def links(items, current):
    current = "/" if current == "index.html" else current
    return "\n".join(f'<a href="{href}"' + (' class="on" aria-current="page"' if href == current else "") + f">{label}</a>"
                     for href, label in items)


def parse(text):
    head, rest = text.split("---css\n", 1)
    css, main = rest.split("---main\n", 1)
    meta = dict(line.split(": ", 1) for line in head.strip().splitlines())
    return meta, css.strip(), main.strip()


def build(name):
    meta, css, main = parse((SRC / "pages" / name).read_text())
    out = (SRC / "layout.html").read_text()
    if name == NOT_FOUND:   # served for every missing address (even /a/b), so it must not claim one as its own
        out = re.sub(r'<link rel="canonical"[^>]*>\n', '<meta name="robots" content="noindex">\n', out)
        out = re.sub(r'<meta property="og:url"[^>]*>\n', "", out)
    for key, val in (("@@TITLE@@", html.escape(meta["title"])), ("@@DESC@@", html.escape(meta["desc"])),
                     ("@@URLPATH@@", "" if name == "index.html" else name), ("@@FAVICON@@", FAVICON),
                     ("@@CSS@@", (SRC / "shared.css").read_text().strip()), ("@@PAGECSS@@", css),
                     ("@@NAV@@", links(NAV, name)), ("@@FOOTNAV@@", links(FOOT, name)), ("@@MAIN@@", main)):
        out = out.replace(key, val)
    if name == NOT_FOUND:   # root-relative links, so they work from /a/b too (the CSP's base-uri 'none' blocks <base>)
        out = re.sub(r'(href|src)="(?![a-z]+:|/|#)', r'\1="/', out)
    return out


def git(*args):
    return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True, check=True).stdout.strip()


def lastmod(name, built, old):
    shown = subprocess.run(["git", "-C", str(ROOT), "show", f"HEAD:{name}"], capture_output=True, text=True)
    committed = shown.stdout if shown.returncode == 0 else None
    if built != committed:
        date = datetime.date.today().isoformat()
    else:
        date = git("log", "-1", "--format=%cs", "--", name)
    return max(date, old.get(name, ""))


def sitemap(pages):
    path = ROOT / "sitemap.xml"
    old = {("index.html" if loc == "" else loc): mod for loc, mod in
           re.findall(r"<loc>" + re.escape(SITE) + r"([^<]*)</loc><lastmod>([^<]+)</lastmod>",
                      path.read_text() if path.exists() else "")}
    order = ["index.html", "services.html", "pricing.html", "about.html", "contact.html", "privacy.html"]
    names = sorted((n for n in pages if n != NOT_FOUND), key=lambda n: (order.index(n) if n in order else len(order), n))
    rows = "".join(f"<url><loc>{SITE}{'' if n == 'index.html' else n}</loc><lastmod>{lastmod(n, pages[n], old)}</lastmod></url>\n"
                   for n in names)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
            + rows + "</urlset>\n")


def main():
    check = "--check" in sys.argv
    stale = []
    pages = {}
    for page in sorted((SRC / "pages").glob("*.html")):
        built = pages[page.name] = build(page.name)
        target = ROOT / page.name
        if check:
            if not target.exists() or target.read_text() != built:
                stale.append(page.name)
        else:
            target.write_text(built)
    built = sitemap(pages)
    if check:
        if (ROOT / "sitemap.xml").read_text() != built:
            stale.append("sitemap.xml")
    else:
        (ROOT / "sitemap.xml").write_text(built)
    if stale:
        print("out of date: " + " ".join(stale))
        sys.exit(1)


if __name__ == "__main__":
    main()
