"""Unit tests with a mocked transport: no network or API key needed.

Run: python -m unittest discover -s tests   (or: pytest)
"""
import json
import unittest

import httpx

from amazonscraperapi import AmazonScraperAPI, AmazonScraperAPIError


def make_client(status=200, body=None):
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(status, content=json.dumps(body if body is not None else {"ok": True}).encode())

    client = AmazonScraperAPI("asa_test_key", base_url="https://api.example.test")
    client._client = httpx.Client(transport=httpx.MockTransport(handler))
    return client, calls


class ClientTest(unittest.TestCase):
    def test_product_sends_zip_code(self):
        client, calls = make_client()
        client.product(query="B09HN3Q81F", zip_code="10001")
        req = calls[0]
        self.assertEqual(req.url.path, "/api/v1/amazon/product")
        self.assertEqual(req.url.params["api_key"], "asa_test_key")
        self.assertEqual(req.url.params["zip_code"], "10001")

    def test_product_omits_zip_code_by_default(self):
        client, calls = make_client()
        client.product(query="B09HN3Q81F")
        self.assertNotIn("zip_code", calls[0].url.params)

    def test_search_sends_zip_code(self):
        client, calls = make_client()
        client.search(query="usb c cable", domain="co.uk", zip_code="SW1A 1AA")
        self.assertEqual(calls[0].url.path, "/api/v1/amazon/search")
        self.assertEqual(calls[0].url.params["zip_code"], "SW1A 1AA")

    def test_offers_params(self):
        client, calls = make_client(body={"asin": "B09HN3Q81F", "offers": [], "pages_fetched": 2})
        out = client.offers(
            query="B09HN3Q81F",
            domain="de",
            all_pages=True,
            max_pages=2,
            condition="new",
            prime_only=True,
            zip_code="10115",
        )
        p = calls[0].url.params
        self.assertEqual(calls[0].method, "GET")
        self.assertEqual(calls[0].url.path, "/api/v1/amazon/offers")
        self.assertEqual(p["query"], "B09HN3Q81F")
        self.assertEqual(p["domain"], "de")
        self.assertEqual(p["all_pages"], "true")
        self.assertEqual(p["max_pages"], "2")
        self.assertEqual(p["condition"], "new")
        self.assertEqual(p["prime_only"], "true")
        self.assertEqual(p["zip_code"], "10115")
        self.assertNotIn("page", p)
        self.assertEqual(out["pages_fetched"], 2)

    def test_offers_single_page(self):
        client, calls = make_client()
        client.offers(query="B09HN3Q81F", page=3)
        p = calls[0].url.params
        self.assertEqual(p["page"], "3")
        self.assertNotIn("all_pages", p)
        self.assertNotIn("prime_only", p)

    def test_bestsellers_params(self):
        client, calls = make_client()
        client.bestsellers(domain="com", list="new_releases", category="281407", page=2)
        p = calls[0].url.params
        self.assertEqual(calls[0].url.path, "/api/v1/amazon/bestsellers")
        self.assertEqual(p["list"], "new_releases")
        self.assertEqual(p["category"], "281407")
        self.assertEqual(p["page"], "2")

    def test_bestseller_categories(self):
        client, calls = make_client()
        client.bestseller_categories(domain="de", category="ce-de")
        self.assertEqual(calls[0].url.path, "/api/v1/amazon/bestsellers/categories")
        self.assertEqual(calls[0].url.params["category"], "ce-de")
        self.assertNotIn("page", calls[0].url.params)

    def test_error_code(self):
        client, _ = make_client(status=502, body={"error": "location_unavailable", "retryable": True})
        with self.assertRaises(AmazonScraperAPIError) as ctx:
            client.offers(query="B09HN3Q81F", zip_code="10001")
        self.assertEqual(ctx.exception.status_code, 502)
        self.assertEqual(ctx.exception.code, "location_unavailable")


if __name__ == "__main__":
    unittest.main()
