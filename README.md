# SEO Keyword Cannibalization & Content Refresh Audit

**Which articles should you review first?** Start with a sitemap or a list of URLs. Compare titles, headings and article text to find overlapping pages. Export a ranked editing queue with reasons for each recommendation.

[Run on Apify](https://apify.com/shui000/seo-cannibalization-content-decay-auditor) · [View sample output](https://github.com/tomoxaomitomy2732-pixel/actor-examples/blob/main/content_audit-result.json) · [Copy sample input](https://github.com/tomoxaomitomy2732-pixel/actor-examples/blob/main/content_audit-input.json)

## What a saved run found

In a saved audit of **15 Yoast pages**, the tool flagged 3 pairs for possible overlap and suggested refreshing 14 pages. It recommended zero merges. Two articles can share vocabulary while answering different questions.

![Example dashboard for SEO Keyword Cannibalization & Content Refresh Audit](https://raw.githubusercontent.com/tomoxaomitomy2732-pixel/seo-cannibalization-content-decay-auditor/main/assets/report-preview.png)

## Try the example

1. In Apify, open **Input** and switch to JSON. Paste the example below.
2. Check the pricing and set a spending limit before starting. Live results depend on which public pages respond.
3. Open the page rows in the dataset. Filter on `recommendedAction` and read `actionReasons`. Compare the search intent of each flagged pair before deciding whether to update or combine the pages.

**Example cost** — 15 audited pages × $0.004 + 1 report × $0.03 = **$0.09**. This assumes the listed events complete. See the Pricing tab for current rates.

```json
{
  "sitemapUrl": "https://yoast.com/post-sitemap.xml",
  "maxPages": 15,
  "includePageDetails": true
}
```

## Read the output

| File or view | When to use it |
| --- | --- |
| `CONTENT_AUDIT_REPORT.html` | Review the dashboard or print it to PDF. |
| `CONTENT_AUDIT_BRIEF.md` | Share the findings with an editor when brief generation is enabled. |
| `CONTENT_AUDIT_REPORT.json` | Inspect the full structured report. |
| Dataset | Export rows to CSV or JSON for further analysis. |

## Scope and limits

Use an XML sitemap or 2–100 explicit URLs. The overlap score combines title and H1 similarity, TF-IDF body similarity and keyword overlap. Decay signals include dates and content length. Verify actual traffic trends and search queries before merging, redirecting or pruning pages. The Actor does not modify your site.

The Actor reads public HTML. JavaScript-only content and blocked pages can leave gaps. Inspect failures before acting on the results.

## Automate the next step

For n8n, review the [example workflow](https://github.com/tomoxaomitomy2732-pixel/seo-cannibalization-content-decay-auditor/tree/main/templates) and add your own credentials before use. Start with a manual run. The [example library](https://github.com/tomoxaomitomy2732-pixel/actor-examples) also includes offline previews for job monitoring, Shopify alerts and company research.
