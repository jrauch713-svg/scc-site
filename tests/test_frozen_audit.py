"""tools/frozen_audit.py: the daily read-only audit of the live site (plan L-20261222-1146-add Part 4b, Orbit TASK
L-20261223-1831-30f). Offline: a fake site and a fake git stand in for the network and the repo.
From the repo root: python3 -m unittest tests/test_frozen_audit.py
"""
import importlib.machinery, importlib.util, json, subprocess, sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOL = ROOT / "tools" / "frozen_audit.py"
NAP = {"business_name": "The Spring Cleaning Crew", "phone_display": "(832) 356-7571", "phone_e164": "+18323567571",
       "email": "quotes@thespringcleaningcrew.com",
       "approved_prices": {"a_few_items": "From $150", "small_load": "From $250", "half_load": "From $400",
                           "full_load": "From $650", "muscle_only_help": "$50/hour, 2-hour minimum",
                           "deposit": "USD 50, credited to the final bill"},
       "forbidden_claims": ["licensed", "insured", "same day", "free pickup", "reviews"]}


def _load():
    loader = importlib.machinery.SourceFileLoader("frozen_audit", str(TOOL))
    spec = importlib.util.spec_from_loader("frozen_audit", loader)
    mod = importlib.util.module_from_spec(spec); loader.exec_module(mod)
    return mod


A = _load() if TOOL.exists() else None
REF_FILES = {p: (ROOT / p).read_bytes() for p in ["index.html", "services.html", "pricing.html", "about.html",
                                                  "contact.html", "privacy.html", "llms.txt", "sitemap.xml",
                                                  "robots.txt", "404.html"]}
NOT_FOUND = REF_FILES["404.html"]


class FakeSite:
    """What thespringcleaningcrew.com serves: the committed files, /pricing for /pricing.html, a 404 page otherwise."""

    def __init__(self, files=None, not_found_status=404, not_found_body=NOT_FOUND):
        self.files = dict(REF_FILES if files is None else files)
        self.nf_status, self.nf_body, self.seen = not_found_status, not_found_body, []

    def __call__(self, url):
        self.seen.append(url)
        path = url.split("thespringcleaningcrew.com/", 1)[1].split("?")[0] or "index.html"
        for candidate in (path, path + ".html"):
            if candidate in self.files:
                return 200, self.files[candidate]
        return self.nf_status, self.nf_body


def git_show(ref, path):
    return REF_FILES[path]


def audit(site=None, nap=None):
    return A.audit(fetch=site or FakeSite(), show=git_show, nap=nap or NAP, ref="origin/main")


def failed(report):
    return {c["check"] for c in report["checks"] if not c["ok"]}


@unittest.skipIf(A is None, "tools/frozen_audit.py missing (RED)")
class Audit(unittest.TestCase):
    def test_a_site_that_matches_main_and_nap_passes(self):
        r = audit()
        self.assertTrue(r["ok"], [c for c in r["checks"] if not c["ok"]])
        self.assertEqual(r["ref"], "origin/main")

    def test_live_drift_from_main_fails(self):
        files = dict(REF_FILES); files["pricing.html"] = REF_FILES["pricing.html"].replace(b"From $650", b"From $700")
        self.assertIn("live_equals_ref", failed(audit(FakeSite(files))))

    def test_missing_page_fails(self):
        files = dict(REF_FILES); del files["about.html"]
        self.assertIn("live_equals_ref", failed(audit(FakeSite(files))))

    def test_short_addresses_must_serve_the_page(self):
        site = FakeSite()
        audit(site)
        self.assertTrue(any(u.endswith("/pricing") for u in site.seen))
        self.assertTrue(any(u.endswith("/services") for u in site.seen))

    def test_a_soft_404_fails(self):
        self.assertIn("not_found", failed(audit(FakeSite(not_found_status=200))))
        self.assertIn("not_found", failed(audit(FakeSite(not_found_body=b"<Error><Code>AccessDenied</Code></Error>"))))

    def test_profile_links_must_be_live(self):
        files = {p: b.replace(b"nextdoor.com/pages/", b"example.com/gone/") for p, b in REF_FILES.items()
                 if p != "index.html"}
        files["index.html"] = REF_FILES["index.html"]
        self.assertIn("profile_links", failed(audit(FakeSite(files))))

    def test_nap_phone_and_email_must_match(self):
        self.assertIn("nap", failed(audit(nap={**NAP, "phone_display": "(832) 476-1941"})))
        self.assertIn("nap", failed(audit(nap={**NAP, "email": "someone@else.com"})))

    def test_prices_must_match_nap(self):
        prices = {**NAP["approved_prices"], "full_load": "From $700"}
        self.assertIn("prices", failed(audit(nap={**NAP, "approved_prices": prices})))
        files = dict(REF_FILES); files["pricing.html"] = REF_FILES["pricing.html"].replace(b"A $50 deposit", b"A deposit")
        self.assertIn("prices", failed(audit(FakeSite(files))))
        files = dict(REF_FILES); files["services.html"] = REF_FILES["services.html"].replace(b"</main>", b"$999</main>")
        self.assertIn("prices", failed(audit(FakeSite(files))))

    def test_forbidden_claims_fail_but_the_disclaimer_line_does_not(self):
        self.assertNotIn("forbidden_claims", failed(audit()))       # llms.txt's "Don't state ... reviews" line
        files = dict(REF_FILES); files["about.html"] = REF_FILES["about.html"].replace(b"</main>", b"Licensed!</main>")
        self.assertIn("forbidden_claims", failed(audit(FakeSite(files))))

    def test_network_error_is_a_failure_not_a_crash(self):
        def broken(url):
            raise OSError("no route")
        r = audit(broken)
        self.assertFalse(r["ok"])


@unittest.skipIf(A is None, "tools/frozen_audit.py missing (RED)")
class Cli(unittest.TestCase):
    def test_refuses_to_run_without_freeze(self):
        r = subprocess.run([sys.executable, "-I", str(TOOL)], capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 2)

    def test_never_fetches_git_or_writes_files(self):
        src = TOOL.read_text()
        self.assertNotIn('"fetch"', src)                       # no git fetch: the ref is frozen as given
        self.assertNotRegex(src, r"open\([^)]*['\"][wa]['\"]")  # no file writes
        self.assertNotRegex(src, r"\.write_(text|bytes)\(")


class RedGuard(unittest.TestCase):
    def test_tool_exists(self):
        self.assertTrue(TOOL.exists(), "tools/frozen_audit.py is the deliverable")


if __name__ == "__main__":
    unittest.main()
