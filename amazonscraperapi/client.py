"""Amazon Scraper API client implementation."""
from __future__ import annotations

import hmac
import hashlib
from typing import Any, Iterable, Mapping, Optional

import httpx


def error_code(body: Any) -> Optional[str]:
    """Error code from a response body, or None.

    The API returns two shapes: ``{"error": "target_unreachable", ...}`` for
    scrape outcomes and ``{"error": {"code": "INVALID_API_KEY", ...}}`` for
    account and limit errors.
    """
    if not isinstance(body, dict):
        return None
    err = body.get("error")
    if isinstance(err, str):
        return err
    if isinstance(err, dict) and isinstance(err.get("code"), str):
        return err["code"]
    return None


class AmazonScraperAPIError(Exception):
    """Raised when the API returns a non-2xx response."""

    def __init__(self, status_code: int, body: Any, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.body = body
        #: e.g. ``"target_unreachable"`` or ``"INSUFFICIENT_CREDITS"``
        self.code = error_code(body)


class AmazonScraperAPI:
    """Synchronous client."""

    def __init__(
        self,
        api_key: str,
        *,
        base_url: str = "https://api.amazonscraperapi.com",
        # 120s: the API's own ceiling. Slow but successful scrapes can take 70s+.
        timeout: float = 120.0,
    ) -> None:
        if not api_key:
            raise ValueError("api_key is required")
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")
        self._client = httpx.Client(
            timeout=timeout,
            headers={
                "User-Agent": "amazonscraperapi-python/0.2.0",
            },
        )

    # ---------- Sync endpoints ----------

    def product(
        self,
        *,
        query: str,
        domain: str = "com",
        language: Optional[str] = None,
        add_html: bool = False,
        zip_code: Optional[str] = None,
    ) -> dict:
        """Scrape a single Amazon product by ASIN.

        ``zip_code`` sets the delivery location (US ZIP ``"10001"``, UK
        postcode ``"SW1A 1AA"``, DE PLZ ``"10115"``, ...): price, Buy Box,
        stock and delivery dates as a shopper there sees them. No extra credits.
        """
        params: dict = {"query": query, "domain": domain}
        if language:
            params["language"] = language
        if add_html:
            params["add_html"] = "true"
        if zip_code:
            params["zip_code"] = zip_code
        return self._request("GET", "/api/v1/amazon/product", params=params)

    def search(
        self,
        *,
        query: str,
        domain: str = "com",
        sort_by: str = "best_match",
        start_page: int = 1,
        pages: int = 1,
        zip_code: Optional[str] = None,
    ) -> dict:
        """Amazon keyword search. Returns ranked product listings.

        ``zip_code`` sets the delivery location (not available for search on amazon.fr).
        """
        params = {
            "query": query,
            "domain": domain,
            "sort_by": sort_by,
            "start_page": start_page,
            "pages": pages,
        }
        if zip_code:
            params["zip_code"] = zip_code
        return self._request("GET", "/api/v1/amazon/search", params=params)

    def offers(
        self,
        *,
        query: str,
        domain: str = "com",
        page: Optional[int] = None,
        all_pages: bool = False,
        max_pages: Optional[int] = None,
        condition: Optional[str] = None,
        prime_only: bool = False,
        zip_code: Optional[str] = None,
    ) -> dict:
        """All sellers' offers for one ASIN (10 per page, 5 credits per page returned).

        ``page`` (1-based) fetches one page; ``all_pages=True`` fetches every
        page up to ``max_pages`` (1-10, default 10). ``condition`` is ``"new"``
        or ``"used"``. ``zip_code`` sets the delivery location.
        """
        params: dict = {"query": query, "domain": domain}
        if page is not None:
            params["page"] = page
        if all_pages:
            params["all_pages"] = "true"
        if max_pages is not None:
            params["max_pages"] = max_pages
        if condition:
            params["condition"] = condition
        if prime_only:
            params["prime_only"] = "true"
        if zip_code:
            params["zip_code"] = zip_code
        return self._request("GET", "/api/v1/amazon/offers", params=params)

    def bestsellers(
        self,
        *,
        domain: str = "com",
        list: str = "best_sellers",
        category: Optional[str] = None,
        page: int = 1,
        country: Optional[str] = None,
    ) -> dict:
        """One Best Sellers or New Releases chart page: 50 ranked products.

        ``list`` is ``"best_sellers"`` or ``"new_releases"``. ``category`` takes a
        browse node id, a department slug, ``slug/node`` or an Amazon chart URL;
        omit it for the all-departments page. ``page`` is 1 (ranks 1-50) or 2
        (ranks 51-100). 5 credits per page; partial pages are free.
        """
        params: dict = {"domain": domain, "list": list, "page": page}
        if category:
            params["category"] = category
        if country:
            params["country"] = country
        return self._request("GET", "/api/v1/amazon/bestsellers", params=params)

    def bestseller_categories(
        self,
        *,
        domain: str = "com",
        list: str = "best_sellers",
        category: Optional[str] = None,
        country: Optional[str] = None,
    ) -> dict:
        """Best Sellers departments and subcategories with node ids. Free, cached 24 h."""
        params: dict = {"domain": domain, "list": list}
        if category:
            params["category"] = category
        if country:
            params["country"] = country
        return self._request("GET", "/api/v1/amazon/bestsellers/categories", params=params)

    # ---------- Async batch ----------

    def create_batch(
        self,
        *,
        endpoint: str,
        items: Iterable[Mapping[str, Any]],
        webhook_url: Optional[str] = None,
    ) -> dict:
        """Create an async batch. Save the returned webhook_signature_secret immediately."""
        body: dict = {"endpoint": endpoint, "items": list(items)}
        if webhook_url:
            body["webhook_url"] = webhook_url
        return self._request("POST", "/api/v1/amazon/batch", json=body)

    def get_batch(self, batch_id: str) -> dict:
        """Poll current status + results of a batch."""
        return self._request("GET", f"/api/v1/amazon/batch/{batch_id}")

    def list_batches(self, *, limit: int = 20) -> dict:
        """List your recent batches."""
        return self._request("GET", "/api/v1/amazon/batch", params={"limit": limit})

    # ---------- Internal ----------

    def _request(
        self,
        method: str,
        path: str,
        *,
        params: Optional[Mapping[str, Any]] = None,
        json: Any = None,
    ) -> dict:
        url = self._base_url + path
        # Auth travels in the query string (?api_key=) - the documented approach.
        merged_params: dict = {"api_key": self._api_key}
        if params:
            merged_params.update(params)
        resp = self._client.request(method, url, params=merged_params, json=json)
        try:
            body = resp.json()
        except ValueError:
            body = None
        if not resp.is_success:
            err = error_code(body) or "request failed"
            raise AmazonScraperAPIError(resp.status_code, body, f"HTTP {resp.status_code}: {err}")
        return body if isinstance(body, dict) else {}

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> "AmazonScraperAPI":
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.close()


def verify_webhook_signature(signature_header: Optional[str], raw_body: bytes, secret: str) -> bool:
    """Verify an inbound webhook signature from Amazon Scraper API.

    Pass ``request.headers.get('X-ASA-Signature')`` and the raw body bytes.
    Returns True if the signature matches.
    """
    if not signature_header:
        return False
    expected = "sha256=" + hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(signature_header, expected)
