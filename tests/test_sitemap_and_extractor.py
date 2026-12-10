"""Unit tests for XML/.gz sitemap parsing and HTML freshness/stale-year extraction."""

from __future__ import annotations

import gzip
from datetime import UTC, datetime

from src.extractor import extract_audited_page
from src.fetcher import FetchedPage
from src.sitemap import parse_sitemap_xml


def test_parse_sitemap_xml_and_gzip() -> None:
    xml_doc = b"""<?xml version="1.0" encoding="UTF-8"?>
    <urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
      <url>
        <loc>https://acme.example.com/blog/post-1</loc>
        <lastmod>2026-09-10</lastmod>
      </url>
      <url>
        <loc>https://acme.example.com/blog/post-2</loc>
        <lastmod>2023-01-05</lastmod>
      </url>
    </urlset>
    """
    children, entries = parse_sitemap_xml(xml_doc)
    assert children == []
    assert len(entries) == 2
    assert entries[0].url == "https://acme.example.com/blog/post-1"
    assert entries[0].lastmod == "2026-09-10"

    # Also verify gzipped sitemap bytes
    gz_bytes = gzip.compress(xml_doc)
    _, gz_entries = parse_sitemap_xml(gz_bytes)
    assert len(gz_entries) == 2


def test_extract_audited_page_detects_dates_and_stale_years(site_fixtures: dict[str, str]) -> None:
    ref_now = datetime(2026, 12, 10, tzinfo=UTC)
    fetched = FetchedPage(
        requested_url="https://acme.example.com/blog/technical-seo-2022",
        final_url="https://acme.example.com/blog/technical-seo-2022",
        status_code=200,
        html=site_fixtures["secondary"],
    )
    page = extract_audited_page(fetched, thin_word_threshold=200, reference_now=ref_now)

    assert page.fetch_error is None
    assert page.stale_year_in_title_or_h1 is True
    assert 2022 in page.stale_years_found
    assert page.last_freshness_date == "2022-04-02"
    assert page.months_since_update is not None and page.months_since_update >= 48
    assert page.is_thin_content is True


def test_iso8601_timestamp_with_time_component_is_parsed() -> None:
    ref_now = datetime(2026, 12, 10, tzinfo=UTC)
    html = """<!doctype html><html><head>
    <title>Test Post</title>
    <meta property="article:modified_time" content="2024-06-11T14:45:02+00:00" />
    </head><body><article><h1>Test Post</h1><p>Content here for testing ISO timestamps.</p></article></body></html>"""
    page = extract_audited_page(
        FetchedPage(requested_url="https://example.com/p", status_code=200, html=html),
        reference_now=ref_now,
    )
    assert page.last_freshness_date == "2024-06-11"
    assert page.months_since_update == 30
