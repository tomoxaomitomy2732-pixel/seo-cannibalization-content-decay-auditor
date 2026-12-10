"""Markdown Content Audit, Cannibalization & Pruning Plan renderer."""

from __future__ import annotations

from .models import AuditedPage, SiteAuditReport


def render_markdown_brief(report: SiteAuditReport, pages: list[AuditedPage]) -> str:
    lines: list[str] = [
        "# SEO Keyword Cannibalization & Content Decay Audit",
        "",
        f"- **Pages Audited:** {report.audited_pages}"
        + (f" ({report.failed_pages} failed)" if report.failed_pages else ""),
        (
            f"- **Action Breakdown:** `KEEP` {report.keep_count} | `REFRESH` {report.refresh_count} | "
            f"`MERGE` {report.merge_count} | `PRUNE` {report.prune_count}"
        ),
        (
            f"- **Cannibalization Pairs:** `{report.cannibalization_pairs_count}` | "
            f"**Avg Decay Score:** `{report.avg_decay_score}/100` | "
            f"**Stale-Year Pages:** `{report.stale_year_pages_count}` | "
            f"**Thin Pages:** `{report.thin_content_pages_count}`"
        ),
        "",
    ]

    if report.priority_recommendations:
        lines.append("## 1. Priority Action Plan")
        lines.append("")
        for idx, rec in enumerate(report.priority_recommendations, 1):
            lines.append(
                f"{idx}. **[{rec.priority.upper()}] {rec.title}** — {rec.recommendation}"
            )
        lines.append("")

    lines.append("## 2. Keyword Cannibalization Conflicts")
    lines.append("")
    if report.cannibalization_pairs:
        lines.append(
            "| Severity | Similarity | Primary (Keep) | Secondary (Act) | Shared Keywords | Resolution |"
        )
        lines.append("| :--- | :---: | :--- | :--- | :--- | :--- |")
        for pair in report.cannibalization_pairs[:20]:
            kws = ", ".join(pair.shared_keywords[:4])
            lines.append(
                f"| {pair.severity.upper()} | `{pair.similarity_score:.2f}` | "
                f"{pair.primary_url} ({pair.primary_word_count}w) | "
                f"{pair.secondary_url} ({pair.secondary_word_count}w) | "
                f"{kws} | `{pair.recommended_resolution}` |"
            )
    else:
        lines.append("No keyword cannibalization conflicts exceeded the configured threshold.")
    lines.append("")

    lines.append("## 3. Content Decay & Pruning Action Matrix")
    lines.append("")
    ok_pages = [p for p in pages if p.fetch_error is None]
    ok_pages.sort(key=lambda p: (-p.decay_score, p.word_count))
    if ok_pages:
        lines.append(
            "| Action | Decay | Words | Updated | Stale Years | Cannib. | URL | Key Reasons |"
        )
        lines.append("| :--- | :---: | :---: | :---: | :---: | :---: | :--- | :--- |")
        for p in ok_pages[:50]:
            years = ", ".join(str(y) for y in p.stale_years_found) or "—"
            reasons = "; ".join(p.action_reasons[:2]).replace("|", "\\|")
            lines.append(
                f"| `{p.recommended_action}` | {p.decay_score} | {p.word_count} | "
                f"{p.last_freshness_date or '—'} | {years} | {p.cannibalization_risk} | "
                f"{p.url} | {reasons} |"
            )
    lines.append("")

    lines.append("## 4. Recommended Next Step for `REFRESH` Pages")
    lines.append("")
    lines.append(
        "Take your highest-priority `REFRESH` URLs above and benchmark them against current SERP winners "
        "using [Competitor Content Gap, GEO & Link Structure Analyzer](https://apify.com/shui000/seo-geo-content-gap-analyzer) "
        "to generate updated H2 outlines, Schema.org fixes, and missing keywords before republishing."
    )
    lines.append("")

    return "\n".join(lines).strip() + "\n"
