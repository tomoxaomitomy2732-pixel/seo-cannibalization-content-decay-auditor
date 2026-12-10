"""Lightweight async HTTP fetcher for public pages and XML sitemaps."""

from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass
from typing import Self

import httpx

DEFAULT_USER_AGENT = (
    "Mozilla/5.0 (compatible; SEOCannibalizationDecayAuditor/0.1; +https://apify.com)"
)
MAX_HTML_BYTES = 5 * 1024 * 1024


@dataclass
class FetchedPage:
    requested_url: str
    final_url: str | None = None
    status_code: int | None = None
    response_time_ms: int | None = None
    html: str = ""
    error: str | None = None
    sitemap_lastmod: str | None = None


class AsyncSiteFetcher:
    """Bounded-concurrency async HTTPX client for site content auditing."""

    def __init__(
        self,
        *,
        timeout_seconds: int = 20,
        max_concurrency: int = 6,
        user_agent: str = DEFAULT_USER_AGENT,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.timeout_seconds = timeout_seconds
        self.semaphore = asyncio.Semaphore(max_concurrency)
        self.headers = {
            "User-Agent": user_agent,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
            "Accept-Encoding": "gzip, deflate",
        }
        self._transport = transport

    async def __aenter__(self) -> Self:
        self.client = httpx.AsyncClient(
            headers=self.headers,
            follow_redirects=True,
            timeout=httpx.Timeout(self.timeout_seconds),
            limits=httpx.Limits(max_connections=20, max_keepalive_connections=10),
            transport=self._transport,
        )
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        await self.client.aclose()

    async def fetch_page(self, url: str, *, sitemap_lastmod: str | None = None) -> FetchedPage:
        start = time.perf_counter()
        last_error: str | None = None

        async with self.semaphore:
            for attempt in range(2):
                try:
                    resp = await self.client.get(url)
                    elapsed_ms = int((time.perf_counter() - start) * 1000)
                    ctype = resp.headers.get("content-type", "")
                    if resp.status_code >= 400:
                        return FetchedPage(
                            requested_url=url,
                            final_url=str(resp.url),
                            status_code=resp.status_code,
                            response_time_ms=elapsed_ms,
                            error=f"HTTP {resp.status_code}",
                            sitemap_lastmod=sitemap_lastmod,
                        )
                    if ctype and "html" not in ctype.lower() and "xml" not in ctype.lower():
                        sample = resp.text[:512].lstrip().lower()
                        if not (sample.startswith("<!doctype") or "<html" in sample):
                            return FetchedPage(
                                requested_url=url,
                                final_url=str(resp.url),
                                status_code=resp.status_code,
                                response_time_ms=elapsed_ms,
                                error=f"Unsupported content-type: {ctype}",
                                sitemap_lastmod=sitemap_lastmod,
                            )

                    raw = resp.content[:MAX_HTML_BYTES]
                    html = raw.decode(resp.encoding or "utf-8", errors="replace")
                    return FetchedPage(
                        requested_url=url,
                        final_url=str(resp.url),
                        status_code=resp.status_code,
                        response_time_ms=elapsed_ms,
                        html=html,
                        sitemap_lastmod=sitemap_lastmod,
                    )
                except (httpx.TimeoutException, httpx.NetworkError, httpx.RemoteProtocolError) as exc:
                    last_error = f"{type(exc).__name__}: {exc}"
                    if attempt == 0:
                        await asyncio.sleep(0.4)
                        continue
                except Exception as exc:  # noqa: BLE001
                    last_error = f"{type(exc).__name__}: {exc}"
                    break

        return FetchedPage(
            requested_url=url,
            response_time_ms=int((time.perf_counter() - start) * 1000),
            error=last_error or "Unknown fetch error",
            sitemap_lastmod=sitemap_lastmod,
        )
