"""Pydantic v2 models for input validation, page auditing, cannibalization, and decay reports."""

from __future__ import annotations

from typing import Literal
from urllib.parse import urlparse

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


def _to_camel(snake: str) -> str:
    parts = snake.split("_")
    return parts[0] + "".join(word.capitalize() for word in parts[1:])


class CamelModel(BaseModel):
    model_config = ConfigDict(
        alias_generator=_to_camel,
        populate_by_name=True,
        extra="ignore",
    )


def _normalize_url(raw: str) -> str:
    cleaned = raw.strip()
    if not cleaned:
        return ""
    if not cleaned.startswith(("http://", "https://")):
        cleaned = f"https://{cleaned}"
    parsed = urlparse(cleaned)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError(f"Invalid HTTP/HTTPS URL: {raw}")
    return cleaned


class ActorInput(CamelModel):
    sitemap_url: str | None = None
    urls: list[str] = Field(default_factory=list, max_length=100)
    include_path_prefix: str | None = None
    max_pages: int = Field(default=15, ge=2, le=100)
    cannibalization_threshold: float = Field(default=0.28, ge=0.15, le=0.85)
    thin_content_word_threshold: int = Field(default=450, ge=100, le=2000)
    include_page_details: bool = True
    include_markdown_brief: bool = True
    max_concurrency: int = Field(default=6, ge=1, le=15)
    timeout_seconds: int = Field(default=20, ge=5, le=60)

    @field_validator("sitemap_url", mode="before")
    @classmethod
    def validate_sitemap_url(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = str(value).strip()
        return _normalize_url(cleaned) if cleaned else None

    @field_validator("include_path_prefix", mode="before")
    @classmethod
    def validate_prefix(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = str(value).strip()
        if not cleaned:
            return None
        return cleaned if cleaned.startswith("/") else f"/{cleaned}"

    @field_validator("urls", mode="before")
    @classmethod
    def validate_urls(cls, value: list[str] | None) -> list[str]:
        if value is None:
            return []
        if not isinstance(value, list):
            raise TypeError("urls must be a list of HTTP/HTTPS URLs")
        seen: set[str] = set()
        out: list[str] = []
        for item in value:
            url = _normalize_url(str(item))
            if url and url not in seen:
                seen.add(url)
                out.append(url)
        return out

    @model_validator(mode="after")
    def require_sitemap_or_urls(self) -> ActorInput:
        if not self.sitemap_url and len(self.urls) < 2:
            raise ValueError(
                "Provide either a valid sitemapUrl or at least 2 page URLs in urls."
            )
        return self


class AuditedPage(CamelModel):
    """Per-page SEO health, freshness, decay score, and recommended action."""

    record_type: Literal["page"] = "page"
    url: str
    final_url: str | None = None
    status_code: int | None = None
    fetch_error: str | None = None

    title: str = ""
    title_length: int = 0
    meta_description: str = ""
    meta_description_length: int = 0
    canonical_url: str | None = None
    canonical_is_self: bool | None = None
    is_noindex: bool = False

    h1_list: list[str] = Field(default_factory=list)
    h2_list: list[str] = Field(default_factory=list)
    word_count: int = 0
    table_count: int = 0
    list_count: int = 0
    internal_link_count: int = 0
    external_link_count: int = 0
    schema_types: list[str] = Field(default_factory=list)
    schema_count: int = 0

    # Freshness & decay signals
    published_date: str | None = None
    modified_date: str | None = None
    sitemap_lastmod: str | None = None
    last_freshness_date: str | None = None
    months_since_update: int | None = None
    stale_years_found: list[int] = Field(default_factory=list)
    stale_year_in_title_or_h1: bool = False
    is_thin_content: bool = False

    # Semantic summary & audit outcome (populated by analyzer)
    top_terms: list[str] = Field(default_factory=list)
    decay_score: int = 0
    cannibalization_risk: Literal["none", "medium", "high"] = "none"
    cannibalization_partners: list[str] = Field(default_factory=list)
    recommended_action: Literal["KEEP", "REFRESH", "MERGE", "PRUNE"] = "KEEP"
    action_reasons: list[str] = Field(default_factory=list)

    # Internal clean body text (excluded from exported JSON)
    main_text: str = Field(default="", exclude=True)


class CannibalizationPair(CamelModel):
    """Two pages on the same site competing for overlapping search intent/keywords."""

    severity: Literal["high", "medium"]
    similarity_score: float
    title_h1_similarity: float
    body_tfidf_cosine: float
    shared_terms_jaccard: float
    shared_keywords: list[str] = Field(default_factory=list)

    primary_url: str
    primary_title: str
    primary_word_count: int
    secondary_url: str
    secondary_title: str
    secondary_word_count: int

    recommended_resolution: Literal["merge_and_301", "differentiate_intent", "canonicalize"]
    rationale: str


class PriorityRecommendation(CamelModel):
    priority: Literal["high", "medium", "low"]
    category: Literal["cannibalization", "content_decay", "thin_content", "technical_seo"]
    title: str
    recommendation: str


class SiteAuditReport(CamelModel):
    """Top-level site content audit summary record."""

    record_type: Literal["summary"] = "summary"
    url: str | None = None
    title: str = "Site Keyword Cannibalization & Content Decay Audit"
    recommended_action: str = "SUMMARY"
    sitemap_url: str | None = None
    audited_pages: int = 0
    failed_pages: int = 0
    failed_urls: list[dict[str, str]] = Field(default_factory=list)

    # Overview counts
    keep_count: int = 0
    refresh_count: int = 0
    merge_count: int = 0
    prune_count: int = 0
    cannibalization_pairs_count: int = 0
    high_decay_pages_count: int = 0
    stale_year_pages_count: int = 0
    thin_content_pages_count: int = 0
    avg_decay_score: float = 0.0
    median_word_count: float = 0.0

    # Summary convenience fields matching Dataset Overview columns
    word_count: int | None = None
    decay_score: int | None = None
    cannibalization_risk: str = "none"
    stale_years_found: list[int] = Field(default_factory=list)
    last_freshness_date: str | None = None
    internal_link_count: int | None = None
    schema_count: int | None = None
    action_reasons: list[str] = Field(default_factory=list)

    # Detailed findings
    cannibalization_pairs: list[CannibalizationPair] = Field(default_factory=list)
    top_decay_pages: list[dict[str, object]] = Field(default_factory=list)
    priority_recommendations: list[PriorityRecommendation] = Field(default_factory=list)
    markdown_brief: str | None = None
