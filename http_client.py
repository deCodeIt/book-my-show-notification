from typing import Protocol, runtime_checkable

from curl_cffi import requests as cffiRequests


@runtime_checkable
class HttpClient(Protocol):
    """Abstraction over the HTTP layer.

    Consumers depend on this protocol instead of a concrete client
    (dependency inversion), so the transport can be swapped freely.
    """

    def get(self, url: str, params: dict = None, headers: dict = None) -> str:
        ...


class RateLimitedError(Exception):
    """The server answered 429; ``retry_after`` is how long it asks us to wait."""

    DEFAULT_RETRY_AFTER = 600

    def __init__(self, retry_after: int = DEFAULT_RETRY_AFTER):
        self.retry_after = retry_after
        super().__init__(f"rate limited (HTTP 429), retry after {retry_after}s")

    @classmethod
    def from_header(cls, value) -> "RateLimitedError":
        try:
            seconds = int(str(value).strip())
        except (TypeError, ValueError):
            seconds = cls.DEFAULT_RETRY_AFTER
        return cls(max(seconds, 1))


class CurlCffiHttpClient:
    """HTTP client that impersonates Chrome's TLS fingerprint.

    Plain ``requests`` is challenged (403) by Cloudflare because of its TLS
    fingerprint, while curl/browser fingerprints pass. curl_cffi reproduces a
    browser fingerprint from Python.
    """

    def __init__(self, impersonate: str = "chrome", timeout: int = 30):
        self.impersonate = impersonate
        self.timeout = timeout

    def get(self, url: str, params: dict = None, headers: dict = None) -> str:
        response = cffiRequests.get(
            url, params=params, headers=headers, impersonate=self.impersonate, timeout=self.timeout
        )
        if response.status_code == 429:
            raise RateLimitedError.from_header(response.headers.get("Retry-After"))
        response.raise_for_status()
        return response.text
