"""The $50 haul-away deposit wording Josh approved (2026-12-23 CT, shared log L-20261223-1607-cfc), word for word, and no
payment handles, account names or payment links anywhere. usage (repo root): python3 -I tests/check_deposit.py
"""
import json, re, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
read = lambda n: (ROOT / n).read_text(encoding="utf-8")
LINE = ("Bigger than a full load? We'll quote it. A $50 deposit books your haul-away and comes off your final bill. "
        "Pay it by Zelle, Cash App, Venmo, or cash when we give your quote.")
ANSWER = ("Yes, $50 to book a haul-away. It comes off your final bill. Pay by Zelle, Cash App, Venmo, or cash at the quote, "
          "and we'll text you the details.")
bad = []
pricing, services, llms = read("pricing.html"), read("services.html"), read("llms.txt")
if f'<p class="small">{LINE}</p>' not in pricing: bad.append("pricing.html: deposit line under the load prices")
if f"<h3>Do I pay a deposit?</h3><p>{ANSWER}</p>" not in pricing: bad.append("pricing.html: visible deposit answer")
faq = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', pricing, re.S).group(1))
answers = [q["acceptedAnswer"]["text"] for q in faq["mainEntity"] if q["name"] == "Do I pay a deposit?"]
if answers != [ANSWER]: bad.append(f"pricing.html JSON-LD deposit answer: {answers}")
if "and reuse what we can. A $50 deposit books your date.</p>" not in services: bad.append("services.html: junk haul-away")
if "\n4. A $50 deposit books the date for haul-aways.\n" not in llms: bad.append("llms.txt: How pricing works step 4")
for f in ["index.html", "services.html", "pricing.html", "about.html", "contact.html", "privacy.html", "404.html",
          "llms.txt", "PRODUCT.md"]:
    text = read(f)
    # Public files only: PRODUCT.md is the design brief, not served (404), and outside the approved wording.
    if (f != "PRODUCT.md" and re.search(r"deposit books (haul-aways|the date for|your date)", text, re.I)
            and "$50 deposit" not in text):
        bad.append(f"{f}: a deposit sentence with no amount")
    # No handle, account name or link: cashtags ($name), @handles next to a payment app, or payment-app URLs.
    if re.search(r"\$[A-Za-z]|(venmo|cash ?app|zelle|paypal)\W{0,3}@|venmo\.com|cash\.app|zellepay|paypal\.(com|me)",
                 text, re.I):
        bad.append(f"{f}: a payment handle, account or link")
print("\n".join(bad) or "deposit wording matches what Josh approved; no payment handles or links")
sys.exit(bool(bad))
