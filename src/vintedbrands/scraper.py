from dataclasses import dataclass

import httpx

VINTED_BASE = "https://www.vinted.co.uk"
CATALOG_API = f"{VINTED_BASE}/api/v2/catalog/items"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/124.0 Safari/537.36",
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "en-GB,en;q=0.9",
}


@dataclass
class Article:
    id: int
    title: str
    price: str
    url: str
    brand: str
    size: str
    image_url: str


def _parse_item(item: dict) -> Article:
    price = item.get("price", {})
    price_str = f"{price.get('amount', '?')} {price.get('currency_code', '')}".strip()
    return Article(
        id=item["id"],
        title=item.get("title", ""),
        price=price_str,
        url=f"{VINTED_BASE}/items/{item['id']}",
        brand=item.get("brand_title", ""),
        size=item.get("size_title", ""),
        image_url=item.get("photo", {}).get("url", ""),
    )


def _scrape_brand(client: httpx.Client, brand: str, limit: int) -> list[Article]:
    params = {"search_text": brand, "per_page": limit, "order": "newest_first"}
    resp = client.get(CATALOG_API, params=params)
    resp.raise_for_status()
    return [_parse_item(item) for item in resp.json().get("items", [])]


def scrape_brands(brands: list[str], limit_per_brand: int = 96) -> list[Article]:
    """Scrape all brands in a single session, deduplicate by article ID."""
    seen: set[int] = set()
    results: list[Article] = []
    failed: list[str] = []

    print(f"Connecting to Vinted...")
    with httpx.Client(headers=HEADERS, follow_redirects=True, timeout=15) as client:
        resp = client.get(VINTED_BASE)
        print(f"Session established (status {resp.status_code})\n")

        for i, brand in enumerate(brands, 1):
            print(f"[{i:2}/{len(brands)}] {brand}", end=" ... ", flush=True)
            try:
                articles = _scrape_brand(client, brand, limit=limit_per_brand)
                new = [a for a in articles if a.id not in seen]
                for a in new:
                    seen.add(a.id)
                    results.append(a)
                print(f"{len(articles)} results, {len(new)} new")
            except httpx.HTTPStatusError as e:
                print(f"HTTP {e.response.status_code} — skipping")
                failed.append(brand)
            except httpx.RequestError as e:
                print(f"network error ({e}) — skipping")
                failed.append(brand)

    if failed:
        print(f"\nFailed brands ({len(failed)}): {', '.join(failed)}")

    return results
