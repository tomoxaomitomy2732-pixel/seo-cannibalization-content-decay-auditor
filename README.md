# SEO Keyword Cannibalization & Content Decay Auditor

**Find internal pages competing against each other, spot outdated/decaying content, and get an automated `KEEP / REFRESH / MERGE / PRUNE` action plan — in seconds, with zero browser overhead.**

Built for **SEO teams, content managers, n8n/Make monthly audit automations, and AI Agents (MCP-ready)**. Point it at your **XML Sitemap** (supports `.xml`, `.xml.gz`, and sitemap indexes) or an explicit list of **2–100 URLs** to receive an interactive **Visual HTML/PDF Dashboard**, a structured **JSON Dataset**, and an executive **Markdown Pruning Plan**.

![SEO Keyword Cannibalization & Content Decay Dashboard Preview](https://raw.githubusercontent.com/tomoxaomitomy2732-pixel/seo-cannibalization-content-decay-auditor/main/assets/report-preview.png)

---

## What This Actor Audits Automatically

1. **Keyword Cannibalization Detection (Pure-Python TF-IDF + Heading Overlap)**
   - Compares every pair of audited pages using a weighted score: **40% Title/H1 overlap** (with automatic brand-suffix stripping like `" | Brand"`), **40% TF-IDF body cosine similarity**, and **20% top-keyword Jaccard overlap**.
   - Automatically picks the stronger **Primary (Keep)** URL vs weaker **Secondary (Act)** URL and recommends `merge_and_301`, `differentiate_intent`, or `canonicalize`.
2. **Content Decay & Outdated Year Scoring (0–100)**
   - Extracts freshness dates from JSON-LD (`dateModified`, `datePublished`), HTML `<meta>`/`<time>` tags, and XML Sitemap `<lastmod>`.
   - Flags pages carrying **outdated year labels** in Titles, H1s, or H2s (e.g., `"Best Tools 2022"`), thin word counts, missing Schema.org JSON-LD, missing meta descriptions, and weak internal linking.
3. **Automated `KEEP / REFRESH / MERGE / PRUNE` Action Matrix**
   - Every audited page receives a concrete action label and prioritized diagnostic reasons — ready to drop straight into Airtable, Google Sheets, Notion, or Jira.
4. **Fast, Lightweight & Transparent Pricing**
   - Pure async HTTP + `lxml` + zero-bloat Python TF-IDF (no headless Chrome overhead). Audits 25–50 pages in seconds for pennies of compute.

---

## Input Example

Provide a `sitemapUrl` (with optional `includePathPrefix` such as `"/blog/"`) or an explicit list of `urls`:

```json
{
  "sitemapUrl": "https://yoast.com/post-sitemap.xml",
  "maxPages": 15,
  "cannibalizationThreshold": 0.28,
  "thinContentWordThreshold": 450,
  "includePageDetails": true,
  "includeMarkdownBrief": true
}
```

---

## Output Formats

1. **`CONTENT_AUDIT_REPORT.html` (Visual Dashboard / Print PDF)**: Self-contained HTML report with inline SVG Health Ring, `KEEP / REFRESH / MERGE / PRUNE` chart, Cannibalization Pairs table, and Full Decay Matrix.
2. **Default Dataset (JSON / CSV / Excel)**: Top-level site summary record + per-page audit rows with `recommendedAction`, `decayScore`, `cannibalizationRisk`, `staleYearsFound`, and `actionReasons`.
3. **`CONTENT_AUDIT_BRIEF.md` & `CONTENT_AUDIT_REPORT.json`**: Ready for Slack digests, Notion docs, n8n workflows, and MCP AI Agents.

---

## Use with n8n, MCP, and Our Companion SEO Actor

- **Scheduled Monthly Audits in n8n**: Import `templates/n8n-content-decay-audit-workflow.json` to scan your `/blog/` sitemap automatically every month and send a cannibalization & decay digest to Slack or email.
- **Pair with Our Full 3-Actor SEO/GEO Suite**:
  - Feed your highest-priority `REFRESH` pages into **[Competitor Content Gap, GEO & Link Structure Analyzer](https://apify.com/shui000/seo-geo-content-gap-analyzer)** to benchmark against current SERP winners and generate updated H2 outlines, Schema.org markup, and AI Search (GEO) upgrades.
  - Planning new scalable page hubs? Run **[Competitor Programmatic SEO (pSEO) Architecture Template Mapper](https://apify.com/shui000/seo-pseo-architecture-template-mapper)** to reverse-engineer competitor sitemap URL patterns, Title/H1 formulas, and unexploited pSEO archetypes.

---

## Transparent Pay-Per-Event Pricing

- **`page-audited`** (Primary): Charged once per successfully fetched & audited page (unreachable URLs are never charged).
- **`audit-report-generated`**: Charged once per completed site cannibalization & decay report (JSON + Markdown + Visual HTML Dashboard).
