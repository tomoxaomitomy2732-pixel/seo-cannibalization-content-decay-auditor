"""Pure-Python TF-IDF Keyword Cannibalization, Content Decay & Pruning Engine."""

from __future__ import annotations

import math
import re
from collections import Counter
from statistics import mean, median

from .models import (
    AuditedPage,
    CannibalizationPair,
    PriorityRecommendation,
    SiteAuditReport,
)

SHORT_KEEP = {
    "ai",
    "bi",
    "db",
    "hr",
    "io",
    "it",
    "js",
    "ml",
    "pr",
    "qa",
    "ui",
    "ux",
    "api",
    "b2b",
    "b2c",
    "cdn",
    "cms",
    "crm",
    "css",
    "csv",
    "cta",
    "ctr",
    "dns",
    "erp",
    "faq",
    "geo",
    "kpi",
    "llm",
    "mcp",
    "nlp",
    "pdf",
    "rag",
    "roi",
    "rss",
    "sdk",
    "seo",
    "sql",
    "ssl",
    "url",
    "vpn",
    "xml",
}

STOPWORDS = {
    "a",
    "about",
    "above",
    "after",
    "all",
    "also",
    "an",
    "and",
    "any",
    "are",
    "as",
    "at",
    "be",
    "because",
    "been",
    "before",
    "best",
    "between",
    "both",
    "but",
    "by",
    "can",
    "complete",
    "could",
    "do",
    "does",
    "each",
    "for",
    "from",
    "get",
    "guide",
    "had",
    "has",
    "have",
    "here",
    "how",
    "if",
    "in",
    "into",
    "is",
    "it",
    "its",
    "just",
    "learn",
    "like",
    "make",
    "many",
    "may",
    "more",
    "most",
    "need",
    "new",
    "no",
    "not",
    "now",
    "of",
    "on",
    "one",
    "only",
    "or",
    "other",
    "our",
    "out",
    "over",
    "page",
    "pages",
    "part",
    "see",
    "should",
    "site",
    "so",
    "some",
    "such",
    "than",
    "that",
    "the",
    "their",
    "them",
    "then",
    "there",
    "these",
    "they",
    "this",
    "those",
    "through",
    "time",
    "to",
    "top",
    "up",
    "use",
    "used",
    "using",
    "very",
    "was",
    "way",
    "we",
    "web",
    "website",
    "were",
    "what",
    "when",
    "where",
    "which",
    "while",
    "who",
    "why",
    "will",
    "with",
    "without",
    "would",
    "you",
    "your",
}

TOKEN_RE = re.compile(r"[a-zA-Z][a-zA-Z0-9+#.-]{1,}|[\u4e00-\u9fff]{2,}")
BRAND_SPLIT_RE = re.compile(r"\s+[|\-—–·•:]\s+")


def _strip_brand_suffix(title: str) -> str:
    """Remove trailing site-brand suffix (e.g., ' | Moz', ' - Ahrefs') from page titles."""
    parts = BRAND_SPLIT_RE.split(title.strip())
    if len(parts) >= 2 and len(parts[-1]) <= 28:
        return " ".join(parts[:-1])
    return title


def _tokenize(text: str) -> list[str]:
    tokens: list[str] = []
    for raw in TOKEN_RE.findall(text.lower()):
        tok = raw.strip(".-")
        if not tok or tok.isdigit() or tok in STOPWORDS:
            continue
        if len(tok) < 3 and tok not in SHORT_KEEP and not ("\u4e00" <= tok[0] <= "\u9fff"):
            continue
        tokens.append(tok)
    return tokens


def _extract_doc_terms(text: str) -> Counter[str]:
    tokens = _tokenize(text)
    counts: Counter[str] = Counter(tokens)
    # Add bigrams for sharper intent matching
    for i in range(len(tokens) - 1):
        if tokens[i] != tokens[i + 1]:
            counts[f"{tokens[i]} {tokens[i + 1]}"] += 1
    return counts


def _jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    union = len(a | b)
    return len(a & b) / union if union else 0.0


def _overlap_coeff(a: set[str], b: set[str]) -> float:
    """Overlap coefficient |A ∩ B| / min(|A|, |B|): handles asymmetric short vs long SEO titles cleanly."""
    if not a or not b:
        return 0.0
    denom = min(len(a), len(b))
    return len(a & b) / denom if denom else 0.0


def _cosine_sim(vec_a: dict[str, float], vec_b: dict[str, float]) -> float:
    if not vec_a or not vec_b:
        return 0.0
    # Iterate over smaller dictionary for speed
    if len(vec_a) > len(vec_b):
        vec_a, vec_b = vec_b, vec_a
    dot = sum(val * vec_b[k] for k, val in vec_a.items() if k in vec_b)
    if dot <= 0:
        return 0.0
    norm_a = math.sqrt(sum(v * v for v in vec_a.values()))
    norm_b = math.sqrt(sum(v * v for v in vec_b.values()))
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot / (norm_a * norm_b)


def _score_page_decay(page: AuditedPage, *, thin_threshold: int) -> tuple[int, list[str]]:
    """Compute a 0-100 Content Decay Score and concrete decay reasons for a single page."""
    score = 0
    reasons: list[str] = []

    # 1. Age since last freshness signal (max 52 pts)
    months = page.months_since_update
    if months is None:
        score += 10
        reasons.append("No published/modified date metadata found")
    elif months >= 60:
        score += 52
        reasons.append(f"Severely outdated content (~{months} months / {months // 12}+ yrs since update)")
    elif months >= 36:
        score += 42
        reasons.append(f"Very stale content (~{months} months since last update)")
    elif months >= 24:
        score += 30
        reasons.append(f"Aging content (~{months} months since last update)")
    elif months >= 18:
        score += 20
        reasons.append(f"Over 18 months since last update ({months} months)")
    elif months >= 12:
        score += 12
        reasons.append(f"Over 12 months since last update ({months} months)")

    # 2. Outdated year mentions in Title/H1/H2 (max 25 pts)
    if page.stale_year_in_title_or_h1:
        score += 25
        years_str = ", ".join(str(y) for y in page.stale_years_found)
        reasons.append(f"Outdated year in Title/H1 ({years_str})")
    elif page.stale_years_found:
        score += 12
        years_str = ", ".join(str(y) for y in page.stale_years_found)
        reasons.append(f"Outdated year in subheadings ({years_str})")

    # 3. Thin content depth (max 20 pts)
    if page.word_count < int(thin_threshold * 0.5):
        score += 20
        reasons.append(f"Severely thin content ({page.word_count} words)")
    elif page.word_count < thin_threshold:
        score += 12
        reasons.append(f"Thin content ({page.word_count} words < {thin_threshold} threshold)")

    # 4. Structural / SEO neglect signals (max 20 pts)
    if page.meta_description_length == 0:
        score += 5
        reasons.append("Missing meta description")
    if page.schema_count == 0:
        score += 5
        reasons.append("No Schema.org JSON-LD markup")
    if page.internal_link_count <= 1 and page.word_count >= 250:
        score += 5
        reasons.append(f"Weak internal linking ({page.internal_link_count} link(s))")
    if page.word_count >= 500 and page.list_count == 0 and page.table_count == 0:
        score += 5
        reasons.append("Wall of text (no lists or tables)")

    return min(100, score), reasons


def _page_strength(page: AuditedPage) -> float:
    """Heuristic authority/depth score to pick the Primary page in a cannibalization pair."""
    return (
        (page.word_count / 120.0)
        + (page.internal_link_count * 0.45)
        + (page.schema_count * 2.0)
        + (3.0 if page.canonical_is_self else 0.0)
        - (page.decay_score * 0.18)
    )


def analyze_site_audit(
    pages: list[AuditedPage],
    *,
    sitemap_url: str | None = None,
    cannibalization_threshold: float = 0.42,
    thin_word_threshold: int = 450,
) -> SiteAuditReport:
    """Run full site keyword cannibalization, content decay, and KEEP/REFRESH/MERGE/PRUNE audit."""
    ok_pages = [p for p in pages if p.fetch_error is None]
    failed_pages = [p for p in pages if p.fetch_error is not None]
    failed_urls = [
        {"url": p.url, "error": p.fetch_error or "Fetch failed"} for p in failed_pages
    ]

    if not ok_pages:
        return SiteAuditReport(
            sitemap_url=sitemap_url,
            url=sitemap_url,
            audited_pages=0,
            failed_pages=len(failed_pages),
            failed_urls=failed_urls,
        )

    # 1. Score Content Decay per page
    decay_reasons_map: dict[str, list[str]] = {}
    for page in ok_pages:
        d_score, d_reasons = _score_page_decay(page, thin_threshold=thin_word_threshold)
        page.decay_score = d_score
        decay_reasons_map[page.url] = d_reasons

    # 2. Build TF-IDF vectors across all audited pages
    n_docs = len(ok_pages)
    doc_term_counts: list[Counter[str]] = []
    df_counter: Counter[str] = Counter()
    title_h1_sets: list[set[str]] = []

    for page in ok_pages:
        clean_title = _strip_brand_suffix(page.title)
        heading_blob = f"{clean_title} {' '.join(page.h1_list)}"
        title_h1_sets.append(set(_tokenize(heading_blob)))

        # Weight headings slightly higher in body term extraction
        combined_text = f"{heading_blob} {heading_blob} {' '.join(page.h2_list)} {page.main_text}"
        counts = _extract_doc_terms(combined_text)
        doc_term_counts.append(counts)
        df_counter.update(counts.keys())

    tfidf_vectors: list[dict[str, float]] = []
    top_term_sets: list[set[str]] = []

    for idx, counts in enumerate(doc_term_counts):
        total = max(sum(counts.values()), 1)
        vec: dict[str, float] = {}
        for term, cnt in counts.items():
            df = df_counter[term]
            # Suppress site-wide boilerplate terms present in >=85% of docs when auditing >=6 pages
            if n_docs >= 6 and (df / n_docs) >= 0.85:
                continue
            tf = (1.0 + math.log(cnt)) / math.log(total + 2.0)
            idf = math.log((n_docs + 1.0) / (df + 1.0)) + 1.0
            vec[term] = tf * idf

        # Keep top 160 weighted features per document for accurate cosine similarity
        top_items = sorted(vec.items(), key=lambda kv: -kv[1])[:160]
        pruned_vec = dict(top_items)
        tfidf_vectors.append(pruned_vec)

        top_15 = [t for t, _ in top_items[:15]]
        ok_pages[idx].top_terms = top_15[:8]
        top_term_sets.append(set(top_15))

    # 3. Pairwise Keyword Cannibalization Detection
    pairs: list[CannibalizationPair] = []
    merge_secondary_urls: set[str] = set()

    for i in range(n_docs):
        for j in range(i + 1, n_docs):
            title_jacc = _jaccard(title_h1_sets[i], title_h1_sets[j])
            title_ovlp = _overlap_coeff(title_h1_sets[i], title_h1_sets[j])
            # Blend Jaccard and overlap when at least 2 meaningful title/H1 tokens match
            shared_title_cnt = len(title_h1_sets[i] & title_h1_sets[j])
            title_sim = (
                (0.5 * title_jacc + 0.5 * title_ovlp) if shared_title_cnt >= 2 else title_jacc
            )
            body_cos = _cosine_sim(tfidf_vectors[i], tfidf_vectors[j])
            top_jacc = _jaccard(top_term_sets[i], top_term_sets[j])

            weighted_raw = (0.45 * title_sim) + (0.35 * body_cos) + (0.20 * top_jacc)
            weighted = round(max(weighted_raw, body_cos * 0.90), 3)
            if weighted < cannibalization_threshold:
                continue

            page_a = ok_pages[i]
            page_b = ok_pages[j]
            if _page_strength(page_a) >= _page_strength(page_b):
                primary, secondary = page_a, page_b
                vec_p, vec_s = tfidf_vectors[i], tfidf_vectors[j]
            else:
                primary, secondary = page_b, page_a
                vec_p, vec_s = tfidf_vectors[j], tfidf_vectors[i]

            shared_ranked = sorted(
                (t for t in vec_p if t in vec_s),
                key=lambda t: -(vec_p[t] + vec_s[t]),
            )[:8]

            high_cutoff = max(cannibalization_threshold + 0.16, 0.46)
            severity = "high" if weighted >= high_cutoff else "medium"

            if secondary.canonical_url and secondary.canonical_is_self is False:
                resolution = "canonicalize"
                rationale = (
                    "Secondary page already uses a non-self canonical; verify it points cleanly to the primary URL "
                    "or consolidate with a 301 redirect."
                )
            elif weighted >= 0.48 or secondary.is_thin_content:
                resolution = "merge_and_301"
                merge_secondary_urls.add(secondary.url)
                rationale = (
                    f"Strong topic overlap ({weighted:.2f}) with weaker/thinner secondary page "
                    f"({secondary.word_count} words vs {primary.word_count} words). "
                    "Fold unique sections into primary URL and 301-redirect secondary."
                )
            else:
                resolution = "differentiate_intent"
                rationale = (
                    f"Moderate keyword overlap ({weighted:.2f}) between two substantial pages. "
                    "Re-angle titles/H1s to target distinct search intents and add clear contextual cross-links."
                )

            pairs.append(
                CannibalizationPair(
                    severity=severity,
                    similarity_score=weighted,
                    title_h1_similarity=round(title_sim, 3),
                    body_tfidf_cosine=round(body_cos, 3),
                    shared_terms_jaccard=round(top_jacc, 3),
                    shared_keywords=shared_ranked,
                    primary_url=primary.url,
                    primary_title=primary.title,
                    primary_word_count=primary.word_count,
                    secondary_url=secondary.url,
                    secondary_title=secondary.title,
                    secondary_word_count=secondary.word_count,
                    recommended_resolution=resolution,
                    rationale=rationale,
                )
            )

            # Annotate both pages
            for p, other_url in ((primary, secondary.url), (secondary, primary.url)):
                if other_url not in p.cannibalization_partners:
                    p.cannibalization_partners.append(other_url)
                if severity == "high" or p.cannibalization_risk == "none":
                    p.cannibalization_risk = severity

    pairs.sort(key=lambda item: (-item.similarity_score, item.primary_url))

    # 4. Classify KEEP / REFRESH / MERGE / PRUNE per page
    for page in ok_pages:
        reasons = list(decay_reasons_map.get(page.url, []))
        if page.cannibalization_partners:
            reasons.insert(
                0,
                f"Overlaps with {len(page.cannibalization_partners)} competing page(s) on site",
            )

        if page.url in merge_secondary_urls:
            page.recommended_action = "MERGE"
        elif (
            page.word_count < int(thin_word_threshold * 0.6)
            and (page.decay_score >= 45 or page.is_noindex or page.internal_link_count == 0)
        ):
            page.recommended_action = "PRUNE"
        elif (
            page.decay_score >= 28
            or page.stale_year_in_title_or_h1
            or page.is_thin_content
            or page.cannibalization_risk in ("medium", "high")
        ):
            page.recommended_action = "REFRESH"
        else:
            page.recommended_action = "KEEP"

        page.action_reasons = reasons[:5] if reasons else ["Healthy depth, freshness, and unique intent"]

    keep_cnt = sum(1 for p in ok_pages if p.recommended_action == "KEEP")
    refresh_cnt = sum(1 for p in ok_pages if p.recommended_action == "REFRESH")
    merge_cnt = sum(1 for p in ok_pages if p.recommended_action == "MERGE")
    prune_cnt = sum(1 for p in ok_pages if p.recommended_action == "PRUNE")
    high_decay_cnt = sum(1 for p in ok_pages if p.decay_score >= 50)
    stale_year_cnt = sum(1 for p in ok_pages if p.stale_years_found)
    thin_cnt = sum(1 for p in ok_pages if p.is_thin_content)

    avg_decay = round(float(mean(p.decay_score for p in ok_pages)), 1)
    med_words = round(float(median(p.word_count for p in ok_pages)), 1)

    top_decay = [
        {
            "url": p.url,
            "title": p.title,
            "recommendedAction": p.recommended_action,
            "decayScore": p.decay_score,
            "wordCount": p.word_count,
            "lastFreshnessDate": p.last_freshness_date,
            "staleYearsFound": p.stale_years_found,
            "reasons": p.action_reasons[:3],
        }
        for p in sorted(ok_pages, key=lambda x: (-x.decay_score, x.word_count))[:12]
    ]

    # 5. Build executive priority recommendations
    recs: list[PriorityRecommendation] = []
    if pairs:
        high_pairs = sum(1 for pr in pairs if pr.severity == "high")
        recs.append(
            PriorityRecommendation(
                priority="high",
                category="cannibalization",
                title=f"Resolve {len(pairs)} keyword cannibalization conflict(s) ({high_pairs} high severity)",
                recommendation=(
                    f"Merge & 301-redirect {merge_cnt} duplicate/weaker secondary page(s) and differentiate "
                    "titles/H1s on overlapping guides so internal pages stop splitting ranking equity."
                ),
            )
        )
    if stale_year_cnt > 0:
        recs.append(
            PriorityRecommendation(
                priority="high",
                category="content_decay",
                title=f"Update {stale_year_cnt} page(s) carrying outdated year labels",
                recommendation=(
                    "Refresh statistics, screenshots, and title/H1 year references to recover CTR and AI Search freshness signals."
                ),
            )
        )
    if high_decay_cnt > 0 or refresh_cnt > 0:
        recs.append(
            PriorityRecommendation(
                priority="high" if high_decay_cnt >= 2 else "medium",
                category="content_decay",
                title=f"Prioritize content refreshes on {refresh_cnt} decaying/aging page(s)",
                recommendation=(
                    "Run top REFRESH candidates through a competitor content gap analyzer to close missing H2 subtopics, "
                    "Schema.org gaps, and internal link density before republishing."
                ),
            )
        )
    if prune_cnt > 0 or thin_cnt > 0:
        recs.append(
            PriorityRecommendation(
                priority="medium",
                category="thin_content",
                title=f"Audit {thin_cnt} thin page(s) ({prune_cnt} flagged for PRUNE)",
                recommendation=(
                    f"Pages under {thin_word_threshold} words dilute crawl budget and topical authority. "
                    "Either expand into comprehensive guides or prune/redirect low-value stubs."
                ),
            )
        )

    all_stale_years = sorted({y for p in ok_pages for y in p.stale_years_found})
    overall_cannib = (
        "high"
        if any(pr.severity == "high" for pr in pairs)
        else ("medium" if pairs else "none")
    )

    return SiteAuditReport(
        url=sitemap_url or ok_pages[0].url,
        sitemap_url=sitemap_url,
        audited_pages=len(ok_pages),
        failed_pages=len(failed_pages),
        failed_urls=failed_urls,
        keep_count=keep_cnt,
        refresh_count=refresh_cnt,
        merge_count=merge_cnt,
        prune_count=prune_cnt,
        cannibalization_pairs_count=len(pairs),
        high_decay_pages_count=high_decay_cnt,
        stale_year_pages_count=stale_year_cnt,
        thin_content_pages_count=thin_cnt,
        avg_decay_score=avg_decay,
        median_word_count=med_words,
        word_count=round(med_words),
        decay_score=round(avg_decay),
        cannibalization_risk=overall_cannib,
        stale_years_found=all_stale_years,
        internal_link_count=round(float(median(p.internal_link_count for p in ok_pages))),
        schema_count=round(float(median(p.schema_count for p in ok_pages))),
        action_reasons=[r.title for r in recs[:3]],
        cannibalization_pairs=pairs[:30],
        top_decay_pages=top_decay,
        priority_recommendations=recs,
    )
