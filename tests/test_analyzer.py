"""Unit tests for TF-IDF cannibalization detection, decay scoring, and KEEP/REFRESH/MERGE/PRUNE."""

from __future__ import annotations

from datetime import UTC, datetime

from src.analyzer import analyze_site_audit
from src.extractor import extract_audited_page
from src.fetcher import FetchedPage


def test_cannibalization_and_action_classification(site_fixtures: dict[str, str]) -> None:
    ref_now = datetime(2026, 12, 10, tzinfo=UTC)
    pages = [
        extract_audited_page(
            FetchedPage(
                requested_url="https://acme.example.com/blog/technical-seo-audit-checklist",
                final_url="https://acme.example.com/blog/technical-seo-audit-checklist",
                status_code=200,
                html=site_fixtures["primary"],
            ),
            thin_word_threshold=150,
            reference_now=ref_now,
        ),
        extract_audited_page(
            FetchedPage(
                requested_url="https://acme.example.com/blog/technical-seo-audit-2022",
                final_url="https://acme.example.com/blog/technical-seo-audit-2022",
                status_code=200,
                html=site_fixtures["secondary"],
            ),
            thin_word_threshold=150,
            reference_now=ref_now,
        ),
        extract_audited_page(
            FetchedPage(
                requested_url="https://acme.example.com/blog/email-deliverability-dmarc",
                final_url="https://acme.example.com/blog/email-deliverability-dmarc",
                status_code=200,
                html=site_fixtures["distinct"],
            ),
            thin_word_threshold=150,
            reference_now=ref_now,
        ),
        extract_audited_page(
            FetchedPage(
                requested_url="https://acme.example.com/blog/news-2021",
                final_url="https://acme.example.com/blog/news-2021",
                status_code=200,
                html=site_fixtures["prune_stub"],
            ),
            thin_word_threshold=150,
            reference_now=ref_now,
        ),
    ]

    report = analyze_site_audit(
        pages,
        cannibalization_threshold=0.40,
        thin_word_threshold=150,
    )

    assert report.audited_pages == 4
    assert report.cannibalization_pairs_count == 1

    pair = report.cannibalization_pairs[0]
    assert pair.primary_url == "https://acme.example.com/blog/technical-seo-audit-checklist"
    assert pair.secondary_url == "https://acme.example.com/blog/technical-seo-audit-2022"
    assert pair.recommended_resolution == "merge_and_301"

    by_url = {p.url: p for p in pages}
    assert by_url["https://acme.example.com/blog/technical-seo-audit-2022"].recommended_action == "MERGE"
    assert by_url["https://acme.example.com/blog/news-2021"].recommended_action == "PRUNE"
    assert by_url["https://acme.example.com/blog/email-deliverability-dmarc"].recommended_action == "KEEP"
    assert by_url["https://acme.example.com/blog/technical-seo-audit-2022"].decay_score >= 60
    assert by_url["https://acme.example.com/blog/email-deliverability-dmarc"].decay_score <= 15
