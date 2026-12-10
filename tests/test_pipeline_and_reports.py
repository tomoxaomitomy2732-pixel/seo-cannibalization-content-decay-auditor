"""End-to-end async pipeline, sitemap discovery, Markdown, and HTML dashboard tests."""

from __future__ import annotations

import httpx
import pytest

from src.models import ActorInput
from src.pipeline import run_site_audit_pipeline


@pytest.mark.asyncio
async def test_full_sitemap_pipeline_and_reports(site_fixtures: dict[str, str]) -> None:
    sitemap_xml = """<?xml version="1.0" encoding="UTF-8"?>
    <urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
      <url><loc>https://acme.example.com/blog/technical-seo-audit-checklist</loc><lastmod>2026-10-01</lastmod></url>
      <url><loc>https://acme.example.com/blog/technical-seo-audit-2022</loc><lastmod>2022-04-02</lastmod></url>
      <url><loc>https://acme.example.com/blog/email-deliverability-dmarc</loc><lastmod>2026-11-15</lastmod></url>
      <url><loc>https://acme.example.com/blog/news-2021</loc><lastmod>2021-05-01</lastmod></url>
      <url><loc>https://acme.example.com/about</loc><lastmod>2026-01-01</lastmod></url>
    </urlset>
    """

    routes = {
        "https://acme.example.com/sitemap.xml": (200, "application/xml", sitemap_xml),
        "https://acme.example.com/blog/technical-seo-audit-checklist": (200, "text/html", site_fixtures["primary"]),
        "https://acme.example.com/blog/technical-seo-audit-2022": (200, "text/html", site_fixtures["secondary"]),
        "https://acme.example.com/blog/email-deliverability-dmarc": (200, "text/html", site_fixtures["distinct"]),
        "https://acme.example.com/blog/news-2021": (200, "text/html", site_fixtures["prune_stub"]),
    }

    def handler(request: httpx.Request) -> httpx.Response:
        status, ctype, body = routes.get(str(request.url), (404, "text/plain", "Not Found"))
        return httpx.Response(status_code=status, headers={"content-type": ctype}, text=body)

    actor_input = ActorInput(
        sitemapUrl="https://acme.example.com/sitemap.xml",
        includePathPrefix="/blog/",
        maxPages=10,
        cannibalizationThreshold=0.40,
        thinContentWordThreshold=150,
    )

    result = await run_site_audit_pipeline(
        actor_input,
        transport=httpx.MockTransport(handler),
    )

    # /about should be filtered out by includePathPrefix="/blog/"
    assert result.report.audited_pages == 4
    assert result.report.cannibalization_pairs_count == 1
    assert result.report.merge_count == 1
    assert result.report.prune_count == 1

    exported = result.report.model_dump(by_alias=True)
    assert exported["recordType"] == "summary"
    assert "cannibalizationPairs" in exported
    assert "topDecayPages" in exported

    assert result.markdown_brief is not None
    assert "# SEO Keyword Cannibalization & Content Decay Audit" in result.markdown_brief
    assert "seo-geo-content-gap-analyzer" in result.markdown_brief

    assert "<!doctype html>" in result.html_report
    assert "Detected Keyword Cannibalization Pairs" in result.html_report
    assert "<svg" in result.html_report
