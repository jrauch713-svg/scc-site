"""The pages, structured data, llms.txt and PRODUCT.md all carry the approved price sheet (Josh 2026-12-20) and no other price."""
import re, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
read = lambda n: (ROOT / n).read_text(encoding="utf-8")
SHEET = {"A few items": 150, "Small load": 250, "Half load": 400, "Full load": 650}
bad = []
pricing, llms, product, home = read("pricing.html"), read("llms.txt"), read("PRODUCT.md"), read("index.html")
for name, usd in SHEET.items():
    if not re.search(rf'<span>{name}<small>[^<]*</small></span><b>From \${usd}</b>', pricing): bad.append(f"pricing.html row: {name}")
    if f"{name.lower()} from ${usd}" not in llms: bad.append(f"llms.txt: {name}")
    if f"| {name} | From ${usd} |" not in product: bad.append(f"PRODUCT.md: {name}")
    if pricing.count(f"{name.lower()} from ${usd}") != 2: bad.append(f"pricing.html FAQ and its JSON-LD: {name}")
if '"minPrice": 150' not in home or home.count('"price": 50,') != 2: bad.append("index.html structured data")
for f in ["index.html", "services.html", "pricing.html", "llms.txt", "PRODUCT.md"]:
    extra = {int(x) for x in re.findall(r"\$(\d+)", read(f))} - set(SHEET.values()) - {50, 25}
    if extra: bad.append(f"{f}: unapproved prices {sorted(extra)}")
print("\n".join(bad) or "prices match the approved sheet"); sys.exit(bool(bad))
