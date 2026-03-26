"""
Tutti.ch scraper.

Tutti uses a server-side rendered Next.js app. The search query is encoded
into an opaque token in the URL path. We use Playwright once per brand to
resolve the search URL and extract the token, then paginate via httpx using
the /_next/data endpoint (no browser overhead for additional pages).
"""
import json
import re
from dataclasses import dataclass

import httpx
from playwright.sync_api import sync_playwright, Page

TUTTI_BASE = "https://www.tutti.ch"
RESULTS_PER_PAGE = 30  # SSR always returns 30 per page


@dataclass
class Article:
    id: str
    title: str
    price: str
    url: str
    brand: str
    size: str
    image_url: str
    location: str


def _parse_node(node: dict) -> Article:
    listing_id = node.get("listingID", "")
    thumb = node.get("thumbnail") or {}
    img = (thumb.get("normalRendition") or {}).get("src", "")
    loc_info = node.get("postcodeInformation") or {}
    location = loc_info.get("locationName", "")
    canton = (loc_info.get("canton") or {}).get("shortName", "")
    if canton:
        location = f"{location} ({canton})"
    return Article(
        id=listing_id,
        title=node.get("title", ""),
        price=node.get("formattedPrice", ""),
        url=f"{TUTTI_BASE}/de/vi/-/-/{listing_id}",
        brand="",
        size="",
        image_url=img,
        location=location,
    )


def _extract_listings_from_next_data(raw: dict) -> tuple[list[Article], int]:
    """Return (articles, total_count) from a __NEXT_DATA__ / _next/data dict."""
    pp = raw.get("props", raw).get("pageProps", raw)
    for q in pp.get("dehydratedState", {}).get("queries", []):
        sd = q.get("state", {}).get("data", {})
        if isinstance(sd, dict) and "listings" in sd:
            listings = sd["listings"]
            edges = listings.get("edges", [])
            total = listings.get("totalCount", 0)
            return [_parse_node(e["node"]) for e in edges], total
    return [], 0


def _get_token_and_build_id(page: Page, brand: str) -> tuple[str, str]:
    """Navigate search box to resolve brand → opaque search token + build_id."""
    page.goto(f"{TUTTI_BASE}/de", wait_until="domcontentloaded", timeout=20_000)
    inp = page.locator('input[placeholder="Was suchst du?"]')
    inp.fill(brand)
    inp.press("Enter")
    page.wait_for_url("**/q/**", timeout=10_000)
    url = page.url

    token_match = re.search(r"/q/[^/?]+/([A-Za-z0-9_=-]+)", url)
    token = token_match.group(1) if token_match else ""

    # Extract build id from __NEXT_DATA__ (needed for /_next/data pagination)
    next_data_str = page.evaluate(
        "() => document.getElementById('__NEXT_DATA__')?.textContent"
    )
    build_id = ""
    if next_data_str:
        nd = json.loads(next_data_str)
        build_id = nd.get("buildId", "")

    return token, build_id


def _fetch_page(
    client: httpx.Client,
    build_id: str,
    token: str,
    page_num: int,
) -> tuple[list[Article], int]:
    url = (
        f"{TUTTI_BASE}/_next/data/{build_id}"
        f"/de/q/suche/{token}.json"
        f"?sorting=newest&page={page_num}&lang=de&slug=suche&slug={token}"
    )
    resp = client.get(url)
    resp.raise_for_status()
    return _extract_listings_from_next_data(resp.json())


def scrape_brands(brands: list[str], limit_per_brand: int = 90) -> list[Article]:
    """Scrape all brands on tutti.ch. Returns deduplicated articles."""
    seen: set[str] = set()
    results: list[Article] = []
    failed: list[str] = []

    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/124.0.0.0 Safari/537.36"
        ),
        "Accept-Language": "de-CH,de;q=0.9,en;q=0.8",
    }

    print("Launching browser to resolve search tokens...")
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        bpage = browser.new_page()

        # Warm up the session
        bpage.goto(f"{TUTTI_BASE}/de", wait_until="domcontentloaded", timeout=20_000)
        build_id = ""
        nd_str = bpage.evaluate(
            "() => document.getElementById('__NEXT_DATA__')?.textContent"
        )
        if nd_str:
            build_id = json.loads(nd_str).get("buildId", "")

        with httpx.Client(headers=headers, follow_redirects=True, timeout=15) as client:
            for i, brand in enumerate(brands, 1):
                print(f"[{i:2}/{len(brands)}] {brand}", end=" ... ", flush=True)
                try:
                    token, build_id_new = _get_token_and_build_id(bpage, brand)
                    if build_id_new:
                        build_id = build_id_new
                    if not token:
                        print("no token — skipping")
                        failed.append(brand)
                        continue

                    brand_articles: list[Article] = []
                    pages_needed = max(1, (limit_per_brand + RESULTS_PER_PAGE - 1) // RESULTS_PER_PAGE)

                    for page_num in range(1, pages_needed + 1):
                        page_articles, total = _fetch_page(client, build_id, token, page_num)
                        brand_articles.extend(page_articles)
                        if len(brand_articles) >= total or len(page_articles) < RESULTS_PER_PAGE:
                            break

                    new = 0
                    for a in brand_articles:
                        if a.id not in seen:
                            seen.add(a.id)
                            results.append(a)
                            new += 1

                    print(f"{len(brand_articles)} results, {new} new")
                except Exception as e:
                    print(f"error ({e}) — skipping")
                    failed.append(brand)

        browser.close()

    if failed:
        print(f"\nFailed brands ({len(failed)}): {', '.join(failed)}")

    return results
