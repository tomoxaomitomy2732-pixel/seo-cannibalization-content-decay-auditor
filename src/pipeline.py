"""End-to-end async site audit pipeline shared by Apify Actor and local CLI."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass

import httpx

from .analyzer import analyze_site_audit
from .brief import render_markdown_brief
from .extractor import extract_audited_page
from .fetcher import AsyncSiteFetcher
from .html_report import render_html_report
from .models import ActorInput, AuditedPage, SiteAuditReport
from .sitemap import SitemapEntry, discover_sitemap_urls


@dataclass
class AuditPipelineResult:
    pages: list[AuditedPage]
    report: SiteAuditReport
    markdown_brief: str | None
    html_report: str


async def run_site_audit_pipeline(
    actor_input: ActorInput,
    *,
    transport: httpx.AsyncBaseTransport | None = None,
) -> AuditPipelineResult:
    """Discover URLs (sitemap + explicit), fetch concurrently, and run cannibalization/decay audit."""
    async with AsyncSiteFetcher(
        timeout_seconds=actor_input.timeout_seconds,
        max_concurrency=actor_input.max_concurrency,
        transport=transport,
    ) as fetcher:
        entries: list[SitemapEntry] = []
        seen: set[str] = set()

        for explicit_url in actor_input.urls:
            if explicit_url not in seen:
                seen.add(explicit_url)
                entries.append(SitemapEntry(url=explicit_url))

        if actor_input.sitemap_url and len(entries) < actor_input.max_pages:
            remaining = actor_input.max_pages - len(entries)
            sitemap_entries = await discover_sitemap_urls(
                fetcher.client,
                actor_input.sitemap_url,
                include_path_prefix=actor_input.include_path_prefix,
                max_pages=remaining,
            )
            for item in sitemap_entries:
                if item.url not in seen:
                    seen.add(item.url)
                    entries.append(item)

        entries = entries[: actor_input.max_pages]

        fetched_pages = await asyncio.gather(
            *(
                fetcher.fetch_page(e.url, sitemap_lastmod=e.lastmod)
                for e in entries
            )
        )

    audited_pages = [
        extract_audited_page(
            fp,
            thin_word_threshold=actor_input.thin_content_word_threshold,
        )
        for fp in fetched_pages
    ]

    report = analyze_site_audit(
        audited_pages,
        sitemap_url=actor_input.sitemap_url,
        cannibalization_threshold=actor_input.cannibalization_threshold,
        thin_word_threshold=actor_input.thin_content_word_threshold,
    )

    brief: str | None = None
    if actor_input.include_markdown_brief:
        brief = render_markdown_brief(report, audited_pages)
        report.markdown_brief = brief

    html_dashboard = render_html_report(report, audited_pages)
    return AuditPipelineResult(
        pages=audited_pages,
        report=report,
        markdown_brief=brief,
        html_report=html_dashboard,
    )
