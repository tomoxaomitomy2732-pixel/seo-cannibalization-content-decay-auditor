"""Local CLI runner to test the Cannibalization & Content Decay Auditor without Apify."""

from __future__ import annotations

import argparse
import asyncio
import json
from pathlib import Path

from .models import ActorInput
from .pipeline import run_site_audit_pipeline


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run SEO Keyword Cannibalization & Content Decay Auditor locally."
    )
    parser.add_argument("--sitemap", dest="sitemap_url", default=None, help="XML sitemap URL.")
    parser.add_argument("--urls", nargs="*", default=[], help="Explicit list of page URLs.")
    parser.add_argument(
        "--prefix", dest="include_path_prefix", default=None, help="Path prefix filter (e.g. /blog/)."
    )
    parser.add_argument("--max-pages", type=int, default=25, help="Max pages to audit.")
    parser.add_argument(
        "--threshold",
        type=float,
        default=0.28,
        help="Cannibalization similarity threshold (0.15-0.85).",
    )
    parser.add_argument("--out-dir", default="local_output", help="Output directory.")
    return parser


async def _run_cli(args: argparse.Namespace) -> None:
    actor_input = ActorInput(
        sitemap_url=args.sitemap_url,
        urls=args.urls,
        include_path_prefix=args.include_path_prefix,
        max_pages=args.max_pages,
        cannibalization_threshold=args.threshold,
    )
    result = await run_site_audit_pipeline(actor_input)

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    json_path = out_dir / "CONTENT_AUDIT_REPORT.json"
    md_path = out_dir / "CONTENT_AUDIT_BRIEF.md"
    html_path = out_dir / "CONTENT_AUDIT_REPORT.html"

    json_path.write_text(
        json.dumps(result.report.model_dump(by_alias=True), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    if result.markdown_brief:
        md_path.write_text(result.markdown_brief, encoding="utf-8")
    html_path.write_text(result.html_report, encoding="utf-8")

    r = result.report
    print(f"Audited pages: {r.audited_pages} (failed: {r.failed_pages})")
    print(f"Cannibalization pairs: {r.cannibalization_pairs_count}")
    print(f"Actions: KEEP={r.keep_count}, REFRESH={r.refresh_count}, MERGE={r.merge_count}, PRUNE={r.prune_count}")
    print(f"Avg Decay Score: {r.avg_decay_score}/100 | Stale-year pages: {r.stale_year_pages_count}")
    print(f"Saved HTML dashboard: {html_path.resolve()}")
    print(f"Saved MD brief:       {md_path.resolve()}")


def main() -> None:
    args = _build_parser().parse_args()
    asyncio.run(_run_cli(args))


if __name__ == "__main__":
    main()
