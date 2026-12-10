"""Async XML sitemap & sitemap-index parser supporting .xml and .xml.gz files."""

from __future__ import annotations

import gzip
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from urllib.parse import urlparse

import httpx


@dataclass
class SitemapEntry:
    url: str
    lastmod: str | None = None


def _strip_ns(tag: str) -> str:
    return tag.rsplit("}", 1)[-1].lower()


def parse_sitemap_xml(xml_bytes: bytes) -> tuple[list[str], list[SitemapEntry]]:
    """Parse XML sitemap bytes into (nested_sitemap_urls, page_entries)."""
    # Decompress gzip if magic header is present
    if xml_bytes[:2] == b"\x1f\x8b":
        try:
            xml_bytes = gzip.decompress(xml_bytes)
        except OSError:
            return [], []

    try:
        root = ET.fromstring(xml_bytes)
    except ET.ParseError:
        return [], []

    root_tag = _strip_ns(root.tag)
    child_sitemaps: list[str] = []
    entries: list[SitemapEntry] = []

    if root_tag == "sitemapindex":
        for node in root:
            if _strip_ns(node.tag) != "sitemap":
                continue
            loc = None
            for child in node:
                if _strip_ns(child.tag) == "loc" and child.text:
                    loc = child.text.strip()
                    break
            if loc:
                child_sitemaps.append(loc)
    elif root_tag == "urlset":
        for node in root:
            if _strip_ns(node.tag) != "url":
                continue
            loc = None
            lastmod = None
            for child in node:
                cname = _strip_ns(child.tag)
                if cname == "loc" and child.text:
                    loc = child.text.strip()
                elif cname == "lastmod" and child.text:
                    lastmod = child.text.strip()[:32]
            if loc:
                entries.append(SitemapEntry(url=loc, lastmod=lastmod))

    return child_sitemaps, entries


async def discover_sitemap_urls(
    client: httpx.AsyncClient,
    sitemap_url: str,
    *,
    include_path_prefix: str | None = None,
    max_pages: int = 25,
    max_child_sitemaps: int = 8,
) -> list[SitemapEntry]:
    """Fetch a sitemap (or sitemap index up to depth 2) and return filtered entries."""
    discovered: list[SitemapEntry] = []
    seen_urls: set[str] = set()
    visited_sitemaps: set[str] = set()
    queue: list[str] = [sitemap_url]

    while queue and len(discovered) < max_pages and len(visited_sitemaps) < max_child_sitemaps:
        current = queue.pop(0)
        if current in visited_sitemaps:
            continue
        visited_sitemaps.add(current)

        try:
            resp = await client.get(current)
            if resp.status_code >= 400:
                continue
            child_sitemaps, entries = parse_sitemap_xml(resp.content)
        except Exception:  # noqa: BLE001, S112
            continue

        for child in child_sitemaps:
            if child not in visited_sitemaps and len(queue) < max_child_sitemaps:
                queue.append(child)

        for entry in entries:
            if entry.url in seen_urls:
                continue
            parsed = urlparse(entry.url)
            if parsed.scheme not in ("http", "https"):
                continue
            # Skip obvious non-HTML binary assets
            path_lower = parsed.path.lower()
            if path_lower.endswith(
                (".pdf", ".jpg", ".jpeg", ".png", ".gif", ".svg", ".webp", ".zip", ".mp4", ".xml")
            ):
                continue
            if include_path_prefix and not parsed.path.startswith(include_path_prefix):
                continue

            seen_urls.add(entry.url)
            discovered.append(entry)
            if len(discovered) >= max_pages:
                break

    return discovered
