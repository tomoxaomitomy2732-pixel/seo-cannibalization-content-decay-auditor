"""Synthetic HTML & sitemap fixtures for deterministic cannibalization and decay testing."""

from __future__ import annotations

import pytest

PRIMARY_SEO_HTML = """<!doctype html>
<html lang="en">
<head>
  <title>Technical SEO Audit Checklist | AcmeSEO</title>
  <meta name="description" content="Complete technical SEO audit checklist covering crawlability, indexing, Core Web Vitals, XML sitemaps, and schema markup." />
  <link rel="canonical" href="https://acme.example.com/blog/technical-seo-audit-checklist" />
  <script type="application/ld+json">
  {
    "@context": "https://schema.org",
    "@type": "Article",
    "datePublished": "2025-11-10",
    "dateModified": "2026-10-01"
  }
  </script>
</head>
<body>
  <article>
    <h1>Technical SEO Audit Checklist</h1>
    <p>A comprehensive technical SEO audit checklist helps search engines crawl and index every critical URL on your domain cleanly.</p>
    <h2>Crawling, Robots.txt, and XML Sitemap Verification</h2>
    <p>Verify XML sitemap coverage, robots.txt crawl directives, canonical tags, and redirect chains to eliminate wasted crawl budget.</p>
    <ul>
      <li>Submit fresh XML sitemaps in Google Search Console</li>
      <li>Eliminate 404 errors and redirect chains</li>
      <li>Validate canonical tags across paginated templates</li>
    </ul>
    <h2>Core Web Vitals and Page Speed Performance</h2>
    <p>Optimize Core Web Vitals metrics including LCP, INP, and CLS to boost organic rankings and mobile user experience across key landing pages.</p>
    <h2>Structured Data and Schema Markup</h2>
    <p>Add JSON-LD schema markup such as Article, BreadcrumbList, and FAQPage so search engines and AI search platforms understand your entities clearly.</p>
    <p>Regular technical SEO audits keep crawl errors low, improve internal linking equity, and ensure fast page speed for users and search crawlers alike. Make sure every template serves clean HTML, compressed images, explicit canonicals, and structured schema markup while monitoring server logs and Search Console index coverage reports every month for unexpected drops in indexed URLs or sudden spikes in soft 404 responses across category pages and editorial guides.</p>
    <a href="/blog/sitemap-guide">Sitemap Guide</a>
    <a href="/blog/cwv">Core Web Vitals</a>
    <a href="/blog/schema">Schema Markup</a>
    <a href="/blog/internal-links">Internal Links</a>
  </article>
</body>
</html>
"""

CANNIBAL_SECONDARY_HTML = """<!doctype html>
<html lang="en">
<head>
  <title>Technical SEO Audit Checklist 2022 | AcmeSEO</title>
  <script type="application/ld+json">
  {
    "@context": "https://schema.org",
    "@type": "Article",
    "datePublished": "2022-03-14",
    "dateModified": "2022-04-02"
  }
  </script>
</head>
<body>
  <article>
    <h1>Technical SEO Audit Checklist for 2022</h1>
    <p>Use this technical SEO audit checklist to verify crawlability, robots.txt, XML sitemaps, Core Web Vitals, and schema markup on your site.</p>
    <h2>XML Sitemaps and Robots.txt Crawl Checks</h2>
    <p>Check XML sitemaps, canonical tags, redirect chains, and Search Console index coverage to fix crawling issues.</p>
    <h2>Core Web Vitals and Schema Markup</h2>
    <p>Optimize LCP, INP, and CLS page speed metrics and deploy JSON-LD schema markup for better search visibility.</p>
  </article>
</body>
</html>
"""

HEALTHY_DISTINCT_HTML = """<!doctype html>
<html lang="en">
<head>
  <title>B2B Email Deliverability &amp; DMARC Configuration | AcmeSEO</title>
  <meta name="description" content="Configure SPF, DKIM, and DMARC DNS records to maximize inbox placement and prevent domain spoofing." />
  <link rel="canonical" href="https://acme.example.com/blog/email-deliverability-dmarc" />
  <script type="application/ld+json">
  {
    "@context": "https://schema.org",
    "@type": "Article",
    "datePublished": "2026-08-01",
    "dateModified": "2026-11-15"
  }
  </script>
</head>
<body>
  <article>
    <h1>B2B Email Deliverability and DMARC Configuration</h1>
    <p>Configuring SPF, DKIM, and DMARC authentication protects sender reputation and maximizes cold email inbox placement across enterprise mailboxes.</p>
    <h2>SPF and DKIM Cryptographic Signing</h2>
    <p>Publish strict SPF TXT records listing authorized outbound mail servers and rotate 2048-bit DKIM keys regularly to pass mailbox provider authentication checks.</p>
    <ul>
      <li>Keep SPF DNS lookups under the 10-lookup RFC limit</li>
      <li>Enable DKIM alignment for custom sending subdomains</li>
      <li>Monitor DMARC aggregate XML reports weekly</li>
    </ul>
    <h2>Domain Warmup and Bounce Hygiene</h2>
    <p>Verify recipient addresses before sending campaigns, keep hard bounce rates below 1%, and enforce one-click unsubscribe headers required by Gmail and Yahoo bulk sender guidelines. Segment engaged subscribers, throttle daily outbound volume on newly provisioned subdomains, monitor blacklist alerts across Spamhaus and Barracuda, and maintain clean dedicated IP pools for transactional alerts versus marketing broadcasts so inbox providers consistently route critical messages to the primary tab rather than spam folders. Document DNS change windows, test BIMI SVG logos once DMARC reaches p=quarantine or p=reject enforcement, and audit third-party CRM senders every quarter to keep authentication aligned.</p>
    <a href="/blog/spf-guide">SPF Guide</a>
    <a href="/blog/dkim-setup">DKIM Setup</a>
    <a href="/blog/warmup">Warmup Playbook</a>
  </article>
</body>
</html>
"""

THIN_PRUNE_STUB_HTML = """<!doctype html>
<html lang="en">
<head>
  <title>Quick News Update 2021 | AcmeSEO</title>
  <meta name="robots" content="noindex, follow" />
</head>
<body>
  <article>
    <h1>Quick News Update 2021</h1>
    <p>We attended a local conference in 2021 and met several partners. Stay tuned for announcements.</p>
  </article>
</body>
</html>
"""


@pytest.fixture
def site_fixtures() -> dict[str, str]:
    return {
        "primary": PRIMARY_SEO_HTML,
        "secondary": CANNIBAL_SECONDARY_HTML,
        "distinct": HEALTHY_DISTINCT_HTML,
        "prune_stub": THIN_PRUNE_STUB_HTML,
    }
