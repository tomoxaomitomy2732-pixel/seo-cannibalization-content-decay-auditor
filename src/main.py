"""Apify Actor entrypoint with Pay-per-event (PPE) monetization support."""

from __future__ import annotations

import asyncio
import json

from apify import Actor
from pydantic import ValidationError

from .models import ActorInput
from .pipeline import run_site_audit_pipeline

# Pay-per-event names (configure matching prices in Apify Console -> Publication -> Monetization)
EVENT_PAGE_AUDITED = "page-audited"
EVENT_AUDIT_REPORT_GENERATED = "audit-report-generated"


async def _safe_charge(event_name: str, count: int = 1) -> None:
    if count <= 0:
        return
    try:
        res = await Actor.charge(event_name=event_name, count=count)
        if res is not None and getattr(res, "event_charge_limit_reached", False):
            Actor.log.warning(f"Max charge limit reached for event '{event_name}'.")
    except Exception as exc:  # noqa: BLE001
        Actor.log.debug(f"Skipping PPE charge for '{event_name}' ({exc})")


async def main() -> None:
    async with Actor:
        raw_input = await Actor.get_input() or {}
        try:
            actor_input = ActorInput.model_validate(raw_input)
        except ValidationError as exc:
            Actor.log.error(f"Invalid Actor input: {exc}")
            await Actor.fail(status_message=f"Invalid Actor input: {exc}")
            return

        Actor.log.info(
            f"Starting SEO Cannibalization & Content Decay Audit "
            f"(sitemap={actor_input.sitemap_url or 'none'}, explicit_urls={len(actor_input.urls)}, "
            f"max_pages={actor_input.max_pages})."
        )

        result = await run_site_audit_pipeline(actor_input)

        # Bill only for successfully audited pages + completed audit report
        if result.report.audited_pages > 0:
            await _safe_charge(EVENT_PAGE_AUDITED, count=result.report.audited_pages)
            await _safe_charge(EVENT_AUDIT_REPORT_GENERATED, count=1)

        summary_dict = result.report.model_dump(by_alias=True, exclude_none=False)
        await Actor.push_data(summary_dict)

        if actor_input.include_page_details and result.pages:
            await Actor.push_data([p.model_dump(by_alias=True) for p in result.pages])

        await Actor.set_value(
            "CONTENT_AUDIT_REPORT.json",
            json.dumps(summary_dict, ensure_ascii=False, indent=2),
            content_type="application/json; charset=utf-8",
        )
        if result.markdown_brief:
            await Actor.set_value(
                "CONTENT_AUDIT_BRIEF.md",
                result.markdown_brief,
                content_type="text/markdown; charset=utf-8",
            )
        await Actor.set_value(
            "CONTENT_AUDIT_REPORT.html",
            result.html_report,
            content_type="text/html; charset=utf-8",
        )

        Actor.log.info(
            f"Audit finished: {result.report.audited_pages} pages, "
            f"{result.report.cannibalization_pairs_count} cannibalization pair(s), "
            f"KEEP={result.report.keep_count}, REFRESH={result.report.refresh_count}, "
            f"MERGE={result.report.merge_count}, PRUNE={result.report.prune_count}."
        )


if __name__ == "__main__":
    asyncio.run(main())
