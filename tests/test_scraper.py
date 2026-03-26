import pytest
import respx
import httpx

from vintedbrands.scraper import scrape, CATALOG_API, VINTED_BASE


FAKE_RESPONSE = {
    "items": [
        {
            "id": 1,
            "title": "Nike Air Max 90",
            "price": {"amount": "45.00", "currency_code": "EUR"},
            "brand_title": "Nike",
            "size_title": "42",
            "photo": {"url": "https://example.com/photo.jpg"},
        }
    ]
}


@respx.mock
def test_scrape_returns_articles():
    respx.get(VINTED_BASE + "/").mock(return_value=httpx.Response(200, text="<html></html>"))
    respx.get(CATALOG_API).mock(return_value=httpx.Response(200, json=FAKE_RESPONSE))

    articles = scrape("nike air max", limit=1)

    assert len(articles) == 1
    assert articles[0].title == "Nike Air Max 90"
    assert articles[0].price == "45.00 EUR"
    assert articles[0].brand == "Nike"
    assert articles[0].url == "https://www.vinted.com/items/1"


@respx.mock
def test_scrape_empty_response():
    respx.get(VINTED_BASE + "/").mock(return_value=httpx.Response(200, text="<html></html>"))
    respx.get(CATALOG_API).mock(return_value=httpx.Response(200, json={"items": []}))

    articles = scrape("xyz_no_results")
    assert articles == []
