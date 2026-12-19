"""Home page structured data check. usage (repo root): python3 -I tests/check_home_ld.py

The home page has one JSON-LD block: a graph of the business and its owner (GEO audit 2026-12-19). Asserts what the
earlier one-line check did (phone, email, Houston and The Woodlands in the area, no street address, no ratings or
reviews), plus: the business type, Spring TX in the area, Josh as founder, and all 7 services linked to real anchors
on the services page, with no "Free-item pickup" name and no placeholder or empty profile links.
"""
import json, re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
B = "https://thespringcleaningcrew.com/"
page = (ROOT / "index.html").read_text()
services = (ROOT / "services.html").read_text()
blocks = re.findall(r'<script type="application/ld\+json">(.*?)</script>', page, re.S)
assert len(blocks) == 1, f"expected one JSON-LD block, found {len(blocks)}"
raw = blocks[0]
nodes = {n["@type"]: n for n in json.loads(raw)["@graph"]}
assert set(nodes) == {"HomeAndConstructionBusiness", "Person"}, sorted(nodes)
biz, josh = nodes["HomeAndConstructionBusiness"], nodes["Person"]

assert biz["@id"] == B + "#business" and biz["url"] == B
assert biz["telephone"] == "+1-832-356-7571" and biz["email"] == "quotes@thespringcleaningcrew.com"
area = json.dumps(biz["areaServed"])
for place in ("Houston", "Spring, TX", "The Woodlands"):
    assert place in area, f"area is missing {place}"
assert "streetAddress" not in raw and "aggregateRating" not in raw and "review" not in raw.lower()
assert "REPLACE" not in raw and "[" + "http" not in raw, "placeholder left in"
assert all(u.startswith("https://") for u in biz.get("sameAs", [])), "sameAs holds something that isn't a profile link"

assert josh["@id"] == B + "about.html#josh" and josh["name"] == "Josh" and josh["worksFor"]["@id"] == biz["@id"]
assert biz["founder"]["@id"] == josh["@id"]

offered = [o["itemOffered"] for o in biz["hasOfferCatalog"]["itemListElement"]]
assert len(offered) == 7, f"expected 7 services, found {len(offered)}"
for svc in offered:
    assert svc["@type"] == "Service" and svc["@id"] == svc["url"], svc
    assert svc["url"].startswith(B + "services.html#"), svc["url"]
    anchor = svc["url"].split("#", 1)[1]
    assert f'id="{anchor}"' in services, f"no anchor {anchor} on services.html"
    assert not re.search(r"free[- ]item pickup|free pickup", svc["name"], re.I), svc["name"]

print(f"home structured data ok: {len(offered)} services, owner {josh['name']}")
