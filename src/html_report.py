"""Zero-dependency single-file interactive HTML + inline SVG Content Audit Dashboard."""

from __future__ import annotations

import html
import math

from .models import AuditedPage, SiteAuditReport


def _esc(value: object) -> str:
    return html.escape(str(value if value is not None else ""), quote=True)


def _pill(text: str, variant: str = "neutral") -> str:
    return f'<span class="pill pill-{variant}">{_esc(text)}</span>'


def _action_variant(action: str) -> str:
    return {
        "KEEP": "good",
        "REFRESH": "warn",
        "MERGE": "indigo",
        "PRUNE": "danger",
    }.get(action, "neutral")


def _svg_action_bars(report: SiteAuditReport) -> str:
    """Horizontal inline SVG bar chart of KEEP / REFRESH / MERGE / PRUNE page distribution."""
    rows = [
        ("KEEP (Healthy)", report.keep_count, "#10b981"),
        ("REFRESH (Update)", report.refresh_count, "#f59e0b"),
        ("MERGE (Consolidate)", report.merge_count, "#6366f1"),
        ("PRUNE (Remove/Redirect)", report.prune_count, "#ef4444"),
    ]
    total = max(report.audited_pages, 1)
    max_val = max((c for _, c, _ in rows), default=1) or 1
    max_w = 240
    parts = [
        '<svg viewBox="0 0 470 185" class="chart-svg" role="img" aria-label="Content Action Distribution">'
    ]
    for idx, (label, count, color) in enumerate(rows):
        y = 14 + idx * 42
        w = max(4.0, (count / max_val) * max_w) if count > 0 else 2.0
        pct = round((count / total) * 100.0)
        parts.append(
            f'<text x="155" y="{y + 18}" text-anchor="end" font-size="12" font-weight="600" fill="#1e293b">{_esc(label)}</text>'
        )
        parts.append(
            f'<rect x="166" y="{y + 5}" width="{max_w}" height="18" rx="6" fill="#f1f5f9"/>'
        )
        parts.append(
            f'<rect x="166" y="{y + 5}" width="{w:.1f}" height="18" rx="6" fill="{color}"/>'
        )
        parts.append(
            f'<text x="{166 + max_w + 10}" y="{y + 18}" font-size="12" font-weight="700" fill="#0f172a">{count} ({pct}%)</text>'
        )
    parts.append("</svg>")
    return "\n".join(parts)


def _svg_health_ring(avg_decay: float) -> str:
    health = max(0, min(100, round(100 - avg_decay)))
    radius = 40
    circ = 2 * math.pi * radius
    offset = circ * (1.0 - health / 100.0)
    color = "#10b981" if health >= 70 else ("#f59e0b" if health >= 45 else "#ef4444")
    return (
        f'<svg viewBox="0 0 100 100" class="ring-svg" aria-label="Site Content Freshness Health">'
        f'<circle cx="50" cy="50" r="{radius}" class="ring-track"/>'
        f'<circle cx="50" cy="50" r="{radius}" class="ring-fill" stroke="{color}" '
        f'stroke-dasharray="{circ:.1f}" stroke-dashoffset="{offset:.1f}" transform="rotate(-90 50 50)"/>'
        f'<text x="50" y="54" text-anchor="middle" class="ring-val">{health}</text>'
        f'<text x="50" y="68" text-anchor="middle" class="ring-sub">Health/100</text>'
        f"</svg>"
    )


def render_html_report(report: SiteAuditReport, pages: list[AuditedPage]) -> str:
    """Render a self-contained visual HTML dashboard for site cannibalization & decay audits."""
    # Priority recommendations
    rec_items = []
    for rec in report.priority_recommendations:
        v = "danger" if rec.priority == "high" else ("warn" if rec.priority == "medium" else "neutral")
        rec_items.append(
            f'<li class="rec-item">'
            f'<div class="rec-head">{_pill(rec.priority.upper(), v)}'
            f'{_pill(rec.category.replace("_", " "), "indigo")}'
            f'<strong>{_esc(rec.title)}</strong></div>'
            f'<p>{_esc(rec.recommendation)}</p>'
            f"</li>"
        )
    recs_html = (
        f'<ul class="rec-list">{"".join(rec_items)}</ul>'
        if rec_items
        else '<p class="muted">No critical cannibalization or decay issues found.</p>'
    )

    # Cannibalization pairs table
    pair_rows = []
    for pair in report.cannibalization_pairs[:20]:
        sev_pill = _pill(pair.severity.upper(), "danger" if pair.severity == "high" else "warn")
        res_pill = _pill(
            pair.recommended_resolution.replace("_", " "),
            "indigo" if pair.recommended_resolution == "merge_and_301" else "neutral",
        )
        kws_html = " ".join(
            f'<span class="kw-tag">{_esc(k)}</span>' for k in pair.shared_keywords[:4]
        )
        pair_rows.append(
            f"<tr>"
            f"<td>{sev_pill}</td>"
            f'<td><strong>{round(pair.similarity_score * 100)}%</strong>'
            f'<div class="muted" style="font-size:11px">Title {round(pair.title_h1_similarity * 100)}% · Body {round(pair.body_tfidf_cosine * 100)}%</div></td>'
            f'<td class="url-cell"><a href="{_esc(pair.primary_url)}" target="_blank" rel="noopener">{_esc(pair.primary_url)}</a>'
            f'<div class="muted" style="font-size:11px">{_esc(pair.primary_title[:60])} ({pair.primary_word_count}w)</div></td>'
            f'<td class="url-cell"><a href="{_esc(pair.secondary_url)}" target="_blank" rel="noopener">{_esc(pair.secondary_url)}</a>'
            f'<div class="muted" style="font-size:11px">{_esc(pair.secondary_title[:60])} ({pair.secondary_word_count}w)</div></td>'
            f"<td>{kws_html}</td>"
            f"<td>{res_pill}</td>"
            f"</tr>"
        )
    pairs_html = (
        '<div class="table-scroll"><table><thead><tr>'
        "<th>Severity</th><th>Overlap</th><th>Primary Page (Keep)</th>"
        "<th>Secondary Page (Act)</th><th>Shared Keywords</th><th>Resolution</th>"
        f"</tr></thead><tbody>{''.join(pair_rows)}</tbody></table></div>"
        if pair_rows
        else '<p class="muted">No keyword cannibalization conflicts detected above threshold.</p>'
    )

    # Full page action matrix
    ok_pages = sorted(
        (p for p in pages if p.fetch_error is None),
        key=lambda p: (-p.decay_score, p.word_count),
    )
    page_rows = []
    for p in ok_pages[:60]:
        act_pill = _pill(p.recommended_action, _action_variant(p.recommended_action))
        decay_cls = "danger" if p.decay_score >= 50 else ("warn" if p.decay_score >= 30 else "good")
        years_str = (
            " ".join(_pill(str(y), "danger") for y in p.stale_years_found)
            if p.stale_years_found
            else '<span class="muted">—</span>'
        )
        cannib_pill = (
            _pill(p.cannibalization_risk.upper(), "danger" if p.cannibalization_risk == "high" else "warn")
            if p.cannibalization_risk != "none"
            else _pill("Clean", "good")
        )
        page_rows.append(
            f"<tr>"
            f"<td>{act_pill}</td>"
            f'<td>{_pill(f"{p.decay_score}/100", decay_cls)}</td>'
            f'<td class="url-cell"><a href="{_esc(p.url)}" target="_blank" rel="noopener">{_esc(p.url)}</a>'
            f'<div class="muted" style="font-size:11px">{_esc(p.title[:68])}</div></td>'
            f"<td>{p.word_count:,}</td>"
            f"<td>{_esc(p.last_freshness_date or '—')}</td>"
            f"<td>{years_str}</td>"
            f"<td>{cannib_pill}</td>"
            f'<td class="muted">{_esc("; ".join(p.action_reasons[:2]))}</td>'
            f"</tr>"
        )
    matrix_html = (
        '<div class="table-scroll"><table><thead><tr>'
        "<th>Action</th><th>Decay</th><th>Page URL &amp; Title</th><th>Words</th>"
        "<th>Updated</th><th>Stale Years</th><th>Cannib.</th><th>Key Reasons</th>"
        f"</tr></thead><tbody>{''.join(page_rows)}</tbody></table></div>"
        if page_rows
        else '<p class="muted">No audited pages available.</p>'
    )

    scope_label = (
        f'<span><strong>Sitemap:</strong> <a href="{_esc(report.sitemap_url)}" target="_blank" rel="noopener">{_esc(report.sitemap_url)}</a></span>'
        if report.sitemap_url
        else f"<span><strong>Audited URLs:</strong> {report.audited_pages} pages</span>"
    )

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>SEO Keyword Cannibalization &amp; Content Decay Audit Report</title>
<style>
  :root {{
    --bg: #f8fafc; --card: #ffffff; --border: #e2e8f0;
    --text: #0f172a; --muted: #64748b;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Inter, sans-serif;
    background: var(--bg); color: var(--text); line-height: 1.5; padding: 26px 20px 44px;
  }}
  .container {{ max-width: 1180px; margin: 0 auto; }}
  .hero {{
    background: linear-gradient(135deg, #1e1b4b 0%, #312e81 50%, #9a3412 100%);
    color: #f8fafc; border-radius: 16px; padding: 24px 28px;
    display: flex; justify-content: space-between; align-items: flex-start; gap: 16px;
    margin-bottom: 20px; box-shadow: 0 10px 25px -10px rgba(30, 27, 75, 0.35);
  }}
  .hero h1 {{ margin: 0 0 8px; font-size: 22px; letter-spacing: -0.02em; }}
  .hero-meta {{ display: flex; flex-wrap: wrap; gap: 14px; font-size: 13px; color: #e2e8f0; }}
  .hero-meta a {{ color: #fde68a; text-decoration: none; }}
  .print-btn {{
    background: rgba(255,255,255,0.16); color: #fff; border: 1px solid rgba(255,255,255,0.3);
    border-radius: 8px; padding: 8px 14px; font-size: 13px; font-weight: 600; cursor: pointer;
  }}
  .grid-4 {{ display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 16px; margin-bottom: 20px; }}
  .grid-2 {{ display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 18px; margin-bottom: 20px; }}
  .card {{
    background: var(--card); border: 1px solid var(--border); border-radius: 14px;
    padding: 20px 22px; margin-bottom: 20px; box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04);
  }}
  .grid-4 > .card, .grid-2 > .card {{ margin-bottom: 0; }}
  h2 {{ margin: 0 0 14px; font-size: 16px; }}
  .kpi-title {{ font-size: 11.5px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.04em; color: var(--muted); }}
  .kpi-big {{ font-size: 32px; font-weight: 700; line-height: 1.15; margin: 8px 0 4px; }}
  .muted {{ color: var(--muted); font-size: 13px; }}
  .ring-wrap {{ display: flex; align-items: center; gap: 14px; margin-top: 6px; }}
  .ring-svg {{ width: 88px; height: 88px; flex-shrink: 0; }}
  .ring-track {{ fill: none; stroke: #e2e8f0; stroke-width: 9; }}
  .ring-fill {{ fill: none; stroke-width: 9; stroke-linecap: round; }}
  .ring-val {{ font-size: 23px; font-weight: 700; fill: #0f172a; }}
  .ring-sub {{ font-size: 9px; fill: #64748b; }}
  .chart-svg {{ width: 100%; height: auto; display: block; }}
  .rec-list {{ list-style: none; padding: 0; margin: 0; display: flex; flex-direction: column; gap: 10px; }}
  .rec-item {{ padding: 11px 13px; border: 1px solid var(--border); border-radius: 10px; background: #f8fafc; }}
  .rec-head {{ display: flex; align-items: center; gap: 7px; flex-wrap: wrap; font-size: 13.5px; margin-bottom: 4px; }}
  .rec-item p {{ margin: 0; font-size: 12.5px; color: #475569; }}
  .pill {{ display: inline-block; padding: 2px 8px; border-radius: 999px; font-size: 11px; font-weight: 600; white-space: nowrap; }}
  .pill-good {{ background: #dcfce7; color: #166534; }}
  .pill-warn {{ background: #fef3c7; color: #92400e; }}
  .pill-danger {{ background: #fee2e2; color: #991b1b; }}
  .pill-indigo {{ background: #e0e7ff; color: #3730a3; }}
  .pill-neutral {{ background: #f1f5f9; color: #475569; }}
  .kw-tag {{ display: inline-block; background: #eef2ff; color: #3730a3; padding: 2px 6px; border-radius: 5px; font-size: 11px; margin: 1px 2px; }}
  .table-scroll {{ overflow-x: auto; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
  th, td {{ text-align: left; padding: 9px 10px; border-bottom: 1px solid var(--border); vertical-align: middle; }}
  th {{ font-size: 11px; text-transform: uppercase; letter-spacing: 0.03em; color: var(--muted); background: #f8fafc; }}
  .url-cell {{ max-width: 260px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }}
  .url-cell a {{ color: #4f46e5; text-decoration: none; font-weight: 500; }}
  .cta-box {{
    background: linear-gradient(90deg, #eef2ff 0%, #ecfdf5 100%);
    border: 1px solid #c7d2fe; border-radius: 12px; padding: 16px 20px; font-size: 13.5px;
  }}
  .cta-box a {{ color: #4338ca; font-weight: 600; }}
  @media (max-width: 900px) {{
    .grid-4, .grid-2 {{ grid-template-columns: 1fr; }}
    .hero {{ flex-direction: column; }}
  }}
  @media print {{
    body {{ background: #fff; padding: 0; }}
    .print-btn {{ display: none; }}
    .card {{ break-inside: avoid; box-shadow: none; }}
  }}
</style>
</head>
<body>
<div class="container">
  <header class="hero">
    <div>
      <h1>SEO Keyword Cannibalization &amp; Content Decay Audit</h1>
      <div class="hero-meta">
        {scope_label}
        <span><strong>Audited:</strong> {report.audited_pages} pages ({report.failed_pages} failed)</span>
        <span><strong>Median Words:</strong> {report.median_word_count:,.0f}</span>
      </div>
    </div>
    <button class="print-btn" onclick="window.print()">Print / Save PDF</button>
  </header>

  <section class="grid-4">
    <div class="card">
      <div class="kpi-title">Content Health Score</div>
      <div class="ring-wrap">
        {_svg_health_ring(report.avg_decay_score)}
        <div class="muted">Avg Decay Score: <strong>{report.avg_decay_score}/100</strong><br/>High-decay pages: <strong>{report.high_decay_pages_count}</strong></div>
      </div>
    </div>
    <div class="card">
      <div class="kpi-title">Cannibalization Conflicts</div>
      <div class="kpi-big">{report.cannibalization_pairs_count}</div>
      <div class="muted">Pages flagged for <strong>MERGE</strong>: {report.merge_count}</div>
    </div>
    <div class="card">
      <div class="kpi-title">Outdated Year Signals</div>
      <div class="kpi-big">{report.stale_year_pages_count}</div>
      <div class="muted">Pages carrying stale years in titles/headings</div>
    </div>
    <div class="card">
      <div class="kpi-title">Thin / Prune Candidates</div>
      <div class="kpi-big">{report.thin_content_pages_count}</div>
      <div class="muted"><strong>{report.prune_count}</strong> PRUNE · <strong>{report.refresh_count}</strong> REFRESH</div>
    </div>
  </section>

  <section class="grid-2">
    <div class="card">
      <h2>Content Action Distribution (KEEP / REFRESH / MERGE / PRUNE)</h2>
      {_svg_action_bars(report)}
    </div>
    <div class="card">
      <h2>Priority Audit Recommendations</h2>
      {recs_html}
    </div>
  </section>

  <section class="card">
    <h2>Detected Keyword Cannibalization Pairs</h2>
    {pairs_html}
  </section>

  <section class="card">
    <h2>Full Page Content Decay &amp; Pruning Action Matrix</h2>
    {matrix_html}
  </section>

  <section class="cta-box">
    <strong>Next Step for REFRESH Candidates:</strong> Feed your top <code>REFRESH</code> URLs into
    <a href="https://apify.com/shui000/seo-geo-content-gap-analyzer" target="_blank" rel="noopener">Competitor Content Gap, GEO &amp; Link Structure Analyzer</a>
    to uncover missing competitor H2s, Schema.org gaps, and AI Search (GEO) upgrades before republishing.
  </section>
</div>
</body>
</html>
"""
