# amazonscraperapi-sdk

[![PyPI version](https://img.shields.io/pypi/v/amazonscraperapi-sdk)](https://pypi.org/project/amazonscraperapi-sdk/)
[![PyPI downloads](https://img.shields.io/pypi/dm/amazonscraperapi-sdk)](https://pypi.org/project/amazonscraperapi-sdk/)
[![license](https://img.shields.io/pypi/l/amazonscraperapi-sdk)](./LICENSE)

Official Python SDK for **[Amazon Scraper API](https://www.amazonscraperapi.com/)**. Pay only for successful (2xx) responses: each successful request costs 5 credits and failed requests cost 0. Pricing starts at $0.90 / 1,000 requests (5,000 credits) on pay-as-you-go and drops to a flat **$0.50 / 1,000 requests (5,000 credits)** on Custom plans. The free tier is 1,000 requests (5,000 credits), one time, no card. Drop into any Python project to fetch structured Amazon product data, all sellers' offers, Best Sellers and New Releases charts, keyword searches, or queue async batches with webhook callbacks, for any delivery ZIP or postcode.

> **Full docs & endpoint reference:** https://amazonscraperapi.com/docs

## Benchmark (live production, 2026-04)

Measured on our own infrastructure against a 30-query mixed international set:

| Metric | Value |
|---|---|
| Median latency (product, US) | **~2.6 s** |
| P95 latency | **~6 s** |
| P99 latency | ~10.5 s |
| Price | **$0.50 / 1,000 requests (5,000 credits)** on Custom plans |
| Concurrent threads (entry paid plan) | **50** |
| Marketplaces supported | **20+** |
| Billing unit | per successful (2xx) request, 5 credits; failed requests cost 0 |

---

## Install

```bash
pip install amazonscraperapi-sdk
```

Requires Python >= 3.9. Built on `httpx`.

## Quick start - single product

```python
from amazonscraperapi import AmazonScraperAPI

asa = AmazonScraperAPI(api_key="asa_live_...")

product = asa.product(query="B09HN3Q81F", domain="com")

print(product["title"])
# "LEGEND COOKWARE 5-Ply Stainless Steel Cookware Set, 14-Piece..."
print(product["price"], product["currency"])
# 549.99 USD
print(product["rating"], product["reviews_count"])
# 4.5 865
```

### Example output (trimmed, ~55 fields in total)

```python
{
    "asin": "B09HN3Q81F",
    "title": "LEGEND COOKWARE 5-Ply Stainless Steel Cookware Set, 14-Piece...",
    "brand": "LEGEND COOKWARE",
    "price": 549.99,
    "price_strikethrough": None,
    "currency": "USD",
    "rating": 4.5,
    "reviews_count": 865,
    "stock": "In Stock",
    "is_prime": True,
    "images": ["https://m.media-amazon.com/images/I/71Q3a8JH5NL._AC_SY355_.jpg", "..."],
    "bullet_points": "5-PLY STAINLESS STEEL COOKWARE HEATS EVENLY - Five layers of steel...",
    "sales_rank": [
        {"ladder": [{"name": "Kitchen & Dining", "url": None}], "rank": 36177},
        {"ladder": [{"name": "Kitchen Cookware Sets", "url": None}], "rank": 174},
    ],
}
```

## Keyword search

```python
results = asa.search(
    query="wireless headphones",
    domain="co.uk",
    sort_by="avg_customer_review",
    pages=1,
)

for p in results["products"]:
    # Sponsored cards have sponsored_position instead of organic_position.
    print(p["organic_position"], p["asin"], p["title"], p["price"], p["rating"])
```

## All sellers' offers for an ASIN

`offers()` returns every seller's offer from Amazon's offer panel: price, shipping, condition, seller rating, FBA and the Buy Box winner. 10 offers per page, 5 credits per page returned.

```python
o = asa.offers(query="B09HN3Q81F", domain="com", zip_code="10001")

print(o["total_offers"], o["buybox"]["seller_name"] if o["buybox"] else None)
for offer in o["offers"]:
    print(offer["position"], offer["seller_name"], offer["price"], offer["shipping_price"], offer["condition_code"])

# Every page in one request (5 credits per page returned, capped by max_pages):
everything = asa.offers(query="B09HN3Q81F", all_pages=True, max_pages=3, condition="new")
print(everything["pages_fetched"], everything["has_more"])
```

Filters: `condition` (`"new"` or `"used"`), `prime_only`, `page` (1-based) or `all_pages` with `max_pages` (1-10).

## Best Sellers and New Releases

`bestsellers()` returns one chart page: 50 ranked products with ASIN, title, price, rating and reviews, plus the category's breadcrumbs and subcategory node ids. 5 credits per page; a partial page (`partial: True`) is free.

```python
chart = asa.bestsellers(domain="com", category="electronics", page=1)
for item in chart["items"]:
    print(item["rank"], item["asin"], item["title"], item["price"])

# Hot New Releases, ranks 51-100:
fresh = asa.bestsellers(domain="de", list="new_releases", category="ce-de", page=2)
```

`category` takes a browse node id (`"281407"`), a department slug (`"electronics"`), `"slug/node"`, or an Amazon chart URL. Omit it for the all-departments page.

### Category ids (free)

`bestseller_categories()` returns departments and subcategories with their node ids. It costs 0 credits and is cached for 24 hours.

```python
root = asa.bestseller_categories(domain="com")
print([c["slug"] for c in root["subcategories"]])  # departments

electronics = asa.bestseller_categories(domain="com", category="electronics")
print([(c["name"], c["node"]) for c in electronics["subcategories"]])
```

## Delivery location (ZIP code / postcode)

Pass `zip_code` to `product()`, `search()` or `offers()` to get price, Buy Box, stock and delivery dates as a shopper at that address sees them. No extra credits.

```python
p = asa.product(query="B01N5IB20Q", domain="com", zip_code="96813")
print(p["delivery_location"])
# {'zip_code': '96813', 'city': 'HONOLULU', 'label': 'Deliver to Honolulu 96813', 'country_code': 'US', 'source': 'zip_code'}
```

Supported: `com` (ZIP), `co.uk` (postcode), `de` (PLZ), `fr` (product only), `it`, `es`, `ca`, `com.mx`, `com.br`, `co.jp`, `se`, `pl`, `in`, `sg`. Other marketplaces return 400. If Amazon will not render the requested location you get `502 location_unavailable` (not charged), never data for another address. See the [delivery location guide](https://amazonscraperapi.com/docs/guides/delivery-location).

## Async batch (up to 1,000 ASINs with webhook callback)

```python
batch = asa.create_batch(
    endpoint="amazon.product",
    items=[
        {"query": "B09HN3Q81F", "domain": "com"},
        {"query": "B000ALVUM6", "domain": "de", "language": "de_DE"},
        # ... up to 1,000
    ],
    webhook_url="https://your.server/webhooks/asa",
)

print("batch id:", batch["id"])
# SAVE THIS. Webhook signing secret is returned only once:
print("webhook secret:", batch["webhook_signature_secret"])

# Alternative: poll
status = asa.get_batch(batch["id"])
print(f"{status['processed_count']}/{status['total_count']}")
```

Batch `endpoint` can be `amazon.product`, `amazon.search`, `amazon.offers` or `amazon.bestsellers` (bestsellers items take `{"domain", "list", "category", "page"}` and no `query`).

## Verifying webhook signatures

```python
from amazonscraperapi import verify_webhook_signature
from fastapi import FastAPI, Request, HTTPException
import json, os

app = FastAPI()

@app.post("/webhooks/asa")
async def asa_webhook(request: Request):
    raw = await request.body()
    signature = request.headers.get("X-ASA-Signature")
    if not verify_webhook_signature(signature, raw, secret=os.environ["WEBHOOK_SECRET"]):
        raise HTTPException(401, "invalid signature")
    payload = json.loads(raw)
    # process payload["results"]
```

## What the API solves for you

Building a production-grade Amazon scraper in-house is a 2-4 week engineering project plus permanent maintenance. This SDK wraps [Amazon Scraper API](https://www.amazonscraperapi.com/), which has already solved:

| Pain point | What we handle |
|---|---|
| **Amazon CAPTCHAs / robot pages** | Auto-detected, retried through a heavier proxy tier (datacenter, residential, premium) |
| **Brittle CSS selectors** | Extractors update as Amazon changes layouts. Your code stays the same. |
| **20+ marketplaces** | `amazon.de`, `.co.uk`, `.co.jp`, `.com.br`, and more. Each with marketplace-specific parsing quirks. |
| **Country-matched residential IPs** | `amazon.de` auto-routes through German IPs. |
| **Rotating proxies + anti-fingerprinting** | TLS fingerprints, headers, cookies handled server-side. |
| **Structured JSON output** | Title, price, rating, reviews, variants, seller, images. Parsed. |
| **Batch/async jobs** | 1,000 ASINs submitted, webhook-delivered on completion. |

**Time saved:** a greenfield Python Amazon scraper built to this spec takes roughly 80 engineer-hours (including anti-bot handling and marketplace variants). This SDK is 10 minutes.

## Error handling

Every failed call raises `AmazonScraperAPIError` with `status_code`, `code` (the API's error code, or `None`) and `body` (the parsed JSON body). The SDK does not retry on its own, so match on `e.code` and decide:

```python
import time
from amazonscraperapi import AmazonScraperAPI, AmazonScraperAPIError

asa = AmazonScraperAPI(api_key="asa_live_...")

try:
    product = asa.product(query="B09HN3Q81F", domain="com")
except AmazonScraperAPIError as e:
    if e.code == "INSUFFICIENT_CREDITS":
        pass  # top up
    elif e.code == "RATE_LIMITED":
        time.sleep(e.body["error"].get("retry_after_ms", 1000) / 1000)
    elif e.code == "target_unreachable":
        time.sleep(60)  # not charged; retry once
    else:
        raise
```

| HTTP | `code` | When you see it | Recommended action |
|---|---|---|---|
| 400 | `invalid_params` | Missing `query`, unsupported `domain`, bad `sort_by` | Fix request; don't retry |
| 401 | `INVALID_API_KEY` | Missing, malformed, revoked | Verify `ASA_API_KEY`; rotate if leaked |
| 402 | `INSUFFICIENT_CREDITS` | Balance empty | Top up; renews each billing cycle |
| 404 | `product_not_found` | ASIN delisted, malformed, or not on this marketplace | Don't retry; drop the ASIN |
| 404 | `category_not_found` | No Best Sellers chart for this category on this marketplace | Check the id with `bestseller_categories()` |
| 429 | `RATE_LIMITED` | Over request-rate budget | Wait `error.retry_after_ms`; retry |
| 429 | `CONCURRENCY_LIMIT` | Over plan's parallel cap | Reduce parallelism or upgrade. `X-Concurrency-*` headers guide backoff |
| 502 | `target_unreachable` | Amazon blocked every internal retry (`last_block_reason` says why) | Retry after 60s or more. Not charged |
| 502 | `extraction_failed` | Layout we can't parse | Retry later; report with `X-Request-Id` if it persists. Not charged |
| 502 | `location_unavailable` | Amazon did not accept the requested `zip_code` right now | Retry after 60s or more, or drop `zip_code`. Not charged |
| 503 | `SERVICE_OVERLOADED` | Global circuit breaker | Honor `Retry-After: 60`. Rare |
| 500 | `INTERNAL_ERROR` | Our bug | Report with `X-Request-Id` |

The default request timeout is 120s (the API's own ceiling); override it with `AmazonScraperAPI(api_key=..., timeout=...)`.

**Billing:** each successful request costs 5 credits and failed (non-2xx) requests cost 0, so $0.90 / 1,000 requests (5,000 credits) on pay-as-you-go. Offers cost 5 credits per page returned, a Best Sellers page costs 5 credits (partial pages are free), and the categories endpoint is free. Every response has `X-Request-Id` for traceability: quote it in any support ticket.

## Endpoints

| Method | Endpoint | Cost |
|---|---|---|
| `product()` | `GET /api/v1/amazon/product` | 5 credits |
| `search()` | `GET /api/v1/amazon/search` | 5 credits per page |
| `offers()` | `GET /api/v1/amazon/offers` | 5 credits per page returned |
| `bestsellers()` | `GET /api/v1/amazon/bestsellers` | 5 credits per page; partial pages free |
| `bestseller_categories()` | `GET /api/v1/amazon/bestsellers/categories` | free |
| `create_batch()` / `get_batch()` / `list_batches()` | `/api/v1/amazon/batch` | per item, as above |

## Get an API key

[app.amazonscraperapi.com](https://app.amazonscraperapi.com). **1,000 free requests (5,000 credits), one time, no credit card required.**

## Links

- **Website:** https://www.amazonscraperapi.com/
- **Docs:** https://amazonscraperapi.com/docs
- **Pricing:** https://amazonscraperapi.com/pricing
- **Node SDK:** [amazon-scraper-api-sdk](https://www.npmjs.com/package/amazon-scraper-api-sdk) · **Go SDK:** [github.com/ChocoData-com/amazon-scraper-api-sdk-go](https://github.com/ChocoData-com/amazon-scraper-api-sdk-go) · **CLI:** [amazon-scraper-api-cli](https://www.npmjs.com/package/amazon-scraper-api-cli) · **MCP server:** [amazon-scraper-api-mcp](https://www.npmjs.com/package/amazon-scraper-api-mcp)

## License

MIT
