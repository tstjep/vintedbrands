import argparse
import sys
from datetime import date

from src.vintedbrands.brands import BRANDS
from src.vintedbrands.store import load_seen_ids, save_daily


def _parse_price(price_str: str) -> float | None:
    try:
        return float(price_str.split()[0])
    except (ValueError, IndexError):
        return None


def matches_filter(article, age, size, price_min, price_max) -> bool:
    s = article.size.lower()
    if age and age.lower() not in s:
        return False
    if size and size.lower() not in s:
        return False
    if price_min is not None or price_max is not None:
        p = _parse_price(article.price)
        if p is None:
            return False
        if price_min is not None and p < price_min:
            return False
        if price_max is not None and p > price_max:
            return False
    return True


def parse_price_arg(value: str) -> tuple[float | None, float | None]:
    """Accept '20', '10-50', '10-' style ranges."""
    value = value.strip()
    if "-" in value.lstrip("-"):
        idx = value.index("-", 1) if value.startswith("-") else value.index("-")
        lo, hi = value[:idx].strip(), value[idx + 1:].strip()
        return (float(lo) if lo else None, float(hi) if hi else None)
    return (None, float(value))


parser = argparse.ArgumentParser(description="Scrape listings for tracked brands.")
parser.add_argument("--site",  choices=["vinted", "tutti"], default="vinted",
                    help="Site to scrape (default: vinted)")
parser.add_argument("--age",   help='Filter by age, e.g. "3 years" or "12-18 months"')
parser.add_argument("--size",  help='Filter by CM size, e.g. "80" or "92"')
parser.add_argument("--price", help='Filter by price, e.g. "20", "10-50", "5-"')
args = parser.parse_args()

today = date.today()

try:
    if args.site == "tutti":
        from src.vintedbrands.tutti import scrape_brands
    else:
        from src.vintedbrands.scraper import scrape_brands

    articles = scrape_brands(BRANDS)
except Exception as e:
    print(f"Fatal error: {e}", file=sys.stderr)
    sys.exit(1)

# Drop anything already seen this week
seen_ids = load_seen_ids(today)
articles = [a for a in articles if str(a.id) not in {str(i) for i in seen_ids}]
print(f"\n{len(articles)} new articles this run ({len(seen_ids)} already seen this week)")

# Save before filtering so all results are tracked regardless of filter
json_path, html_path = save_daily(articles, today)
print(f"Saved → {html_path}")

# Apply optional filters for display only
price_min, price_max = parse_price_arg(args.price) if args.price else (None, None)
if args.age or args.size or args.price:
    articles = [a for a in articles if matches_filter(a, args.age, args.size, price_min, price_max)]
    label = " / ".join(filter(None, [args.age, args.size, args.price and f"£{args.price}"]))
    print(f"Showing: {label} ({len(articles)} articles)")

print()
for a in articles:
    print(f"[{a.price:>10}] {a.brand} — {a.title}  ({a.size})")
    print(f"            {a.url}")
