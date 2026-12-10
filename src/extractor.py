"""HTML content, freshness date, outdated year, and SEO signal extractor."""

from __future__ import annotations

import json
import re
from datetime import UTC, datetime
from typing import Any
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup, Tag

from .fetcher import FetchedPage
from .models import AuditedPage

NOISE_TAGS = [
    "script",
    "style",
    "noscript",
    "svg",
    "iframe",
    "canvas",
    "template",
    "button",
    "form",
]
BOILERPLATE_TAGS = ["nav", "header", "footer", "aside"]
BOILERPLATE_CLASS_RE = re.compile(
    r"(cookie|consent|popup|modal|sidebar|breadcrumb|newsletter|share|social|comment|footer|navbar|menu)",
    re.IGNORECASE,
)
WORD_TOKEN_RE = re.compile(r"[A-Za-z0-9]+(?:['’-][A-Za-z0-9]+)*|[\u4e00-\u9fff]")
YEAR_RE = re.compile(r"\b(201[5-9]|202[0-9])\b")
ISO_DATE_RE = re.compile(r"(20\d{2})-(\d{2})-(\d{2})")


def _clean_text(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def _count_words(text: str) -> int:
    return len(WORD_TOKEN_RE.findall(text))


def _canonical_host(netloc: str) -> str:
    return netloc.lower().split(":", 1)[0].removeprefix("www.")


def _normalize_url_compare(url: str) -> str:
    p = urlparse(url)
    return f"{p.scheme.lower()}://{p.netloc.lower()}{p.path.rstrip('/') or '/'}"


def _parse_iso_date(value: str | None) -> datetime | None:
    if not value:
        return None
    m = ISO_DATE_RE.search(value)
    if not m:
        return None
    try:
        year, month, day = int(m.group(1)), int(m.group(2)), int(m.group(3))
        return datetime(year, month, day, tzinfo=UTC)
    except ValueError:
        return None


def _extract_json_ld_info(soup: BeautifulSoup) -> tuple[list[str], str | None, str | None]:
    schema_types: list[str] = []
    published: str | None = None
    modified: str | None = None

    def _walk_types(obj: Any) -> None:
        if isinstance(obj, dict):
            t = obj.get("@type")
            if isinstance(t, str):
                clean = t.split("/")[-1].strip()
                if clean and clean not in schema_types:
                    schema_types.append(clean)
            elif isinstance(t, list):
                for item in t:
                    if isinstance(item, str):
                        clean = item.split("/")[-1].strip()
                        if clean and clean not in schema_types:
                            schema_types.append(clean)
            graph = obj.get("@graph")
            if isinstance(graph, list):
                for node in graph:
                    _walk_types(node)
        elif isinstance(obj, list):
            for item in obj:
                _walk_types(item)

    def _walk_dates(obj: Any) -> None:
        nonlocal published, modified
        if isinstance(obj, dict):
            if not published and isinstance(obj.get("datePublished"), str):
                published = obj["datePublished"].strip()[:32]
            if not modified and isinstance(obj.get("dateModified"), str):
                modified = obj["dateModified"].strip()[:32]
            for val in obj.values():
                if isinstance(val, (dict, list)):
                    _walk_dates(val)
        elif isinstance(obj, list):
            for item in obj:
                _walk_dates(item)

    for script in soup.find_all("script", attrs={"type": re.compile(r"ld\+json", re.IGNORECASE)}):
        raw = script.string or script.get_text()
        if not raw or not raw.strip():
            continue
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError:
            continue
        _walk_types(parsed)
        _walk_dates(parsed)

    return schema_types, published, modified


def _select_main_container(soup: BeautifulSoup) -> tuple[Tag, bool]:
    for tag_name in ("article", "main"):
        best: Tag | None = None
        best_words = 0
        for cand in soup.find_all(tag_name):
            words = _count_words(cand.get_text(" ", strip=True))
            if words > best_words:
                best = cand
                best_words = words
        if best is not None and best_words >= 80:
            return best, True
    return (soup.body if soup.body is not None else soup), False


def _clone_and_prune(container: Tag, *, drop_boilerplate: bool) -> BeautifulSoup:
    fragment = BeautifulSoup(str(container), "lxml")
    for tag in fragment.find_all(NOISE_TAGS):
        tag.decompose()
    if drop_boilerplate:
        for tag in fragment.find_all(BOILERPLATE_TAGS):
            tag.decompose()
        for tag in list(fragment.find_all(["div", "section"])):
            if tag.parent is None or tag.name in ("body", "html"):
                continue
            attrs_text = " ".join(
                [
                    " ".join(tag.get("class", [])),
                    str(tag.get("id", "")),
                    str(tag.get("role", "")),
                ]
            )
            if (
                attrs_text
                and BOILERPLATE_CLASS_RE.search(attrs_text)
                and _count_words(tag.get_text(" ", strip=True)) < 250
            ):
                tag.decompose()
    return fragment


def extract_audited_page(
    fetched: FetchedPage,
    *,
    thin_word_threshold: int = 450,
    reference_now: datetime | None = None,
) -> AuditedPage:
    """Parse a fetched HTML page into an AuditedPage with freshness and decay signals."""
    now = reference_now or datetime.now(tz=UTC)
    current_year = now.year

    if fetched.error or not fetched.html:
        return AuditedPage(
            url=fetched.requested_url,
            final_url=fetched.final_url,
            status_code=fetched.status_code,
            fetch_error=fetched.error or "Empty HTML",
            sitemap_lastmod=fetched.sitemap_lastmod,
        )

    base_url = fetched.final_url or fetched.requested_url
    soup = BeautifulSoup(fetched.html, "lxml")

    title = _clean_text(soup.title.get_text(" ", strip=True)) if soup.title else ""

    def _meta(attr: str, val: str) -> str:
        tag = soup.find("meta", attrs={attr: re.compile(f"^{re.escape(val)}$", re.IGNORECASE)})
        return _clean_text(str(tag["content"])) if tag and tag.get("content") else ""

    meta_description = _meta("name", "description")
    meta_robots = _meta("name", "robots").lower()
    is_noindex = "noindex" in meta_robots

    canonical_tag = soup.find(
        "link",
        attrs={
            "rel": lambda v: v
            and "canonical" in [x.lower() for x in (v if isinstance(v, list) else [v])]
        },
    )
    canonical_url = (
        urljoin(base_url, str(canonical_tag["href"]).strip())
        if canonical_tag and canonical_tag.get("href")
        else None
    )
    canonical_is_self = (
        _normalize_url_compare(canonical_url) == _normalize_url_compare(base_url)
        if canonical_url
        else None
    )

    schema_types, published_date, modified_date = _extract_json_ld_info(soup)
    if not published_date:
        published_date = _meta("property", "article:published_time") or None
    if not modified_date:
        modified_date = _meta("property", "article:modified_time") or None
    if not published_date and not modified_date:
        time_tag = soup.find("time", attrs={"datetime": True})
        if time_tag and time_tag.get("datetime"):
            published_date = str(time_tag["datetime"]).strip()[:32]

    # Pick freshest valid ISO date among modified_date, sitemap_lastmod, published_date
    candidate_dates: list[tuple[datetime, str]] = []
    for raw_date in (modified_date, fetched.sitemap_lastmod, published_date):
        dt = _parse_iso_date(raw_date)
        if dt is not None and raw_date:
            candidate_dates.append((dt, raw_date[:10]))

    last_freshness_date: str | None = None
    months_since_update: int | None = None
    if candidate_dates:
        freshest_dt, freshest_str = max(candidate_dates, key=lambda x: x[0])
        last_freshness_date = freshest_str
        delta_days = max(0, (now - freshest_dt).days)
        months_since_update = round(delta_days / 30.4)

    container, uses_semantic = _select_main_container(soup)
    fragment = _clone_and_prune(container, drop_boilerplate=not uses_semantic)

    h1_list = [
        _clean_text(h.get_text(" ", strip=True))
        for h in fragment.find_all("h1")
        if _clean_text(h.get_text(" ", strip=True))
    ]
    if not h1_list:
        h1_list = [
            _clean_text(h.get_text(" ", strip=True))
            for h in soup.find_all("h1")
            if _clean_text(h.get_text(" ", strip=True))
        ]
    h2_list = [
        _clean_text(h.get_text(" ", strip=True))
        for h in fragment.find_all("h2")
        if _clean_text(h.get_text(" ", strip=True))
    ]

    main_text = _clean_text(fragment.get_text(" ", strip=True))
    word_count = _count_words(main_text)
    table_count = len(fragment.find_all("table"))
    list_count = len(fragment.find_all(["ul", "ol"]))

    # Detect stale year mentions (e.g., 2018..(current_year - 2) in headings/title, or (current_year - 1) in title/H1)
    title_h1_text = f"{title} {' '.join(h1_list)}"
    title_h1_years = sorted({int(y) for y in YEAR_RE.findall(title_h1_text) if int(y) < current_year})
    heading_years = sorted(
        {
            int(y)
            for y in YEAR_RE.findall(f"{title_h1_text} {' '.join(h2_list)}")
            if int(y) < current_year
        }
    )
    # Also note if title/H1 has a past year (classic SEO content decay signal like "Best SEO Tools 2023")
    stale_year_in_title_or_h1 = bool(title_h1_years)
    stale_years = heading_years

    # Internal / external links inside main content
    base_host = _canonical_host(urlparse(base_url).netloc)
    internal_links = 0
    external_links = 0
    for a_tag in fragment.find_all("a", href=True):
        href = str(a_tag["href"]).strip()
        if not href or href.startswith(("#", "javascript:", "mailto:", "tel:")):
            continue
        resolved = urljoin(base_url, href)
        host = _canonical_host(urlparse(resolved).netloc)
        if not host or host == base_host or host.endswith(f".{base_host}"):
            internal_links += 1
        else:
            external_links += 1

    return AuditedPage(
        url=fetched.requested_url,
        final_url=fetched.final_url,
        status_code=fetched.status_code,
        title=title,
        title_length=len(title),
        meta_description=meta_description,
        meta_description_length=len(meta_description),
        canonical_url=canonical_url,
        canonical_is_self=canonical_is_self,
        is_noindex=is_noindex,
        h1_list=h1_list,
        h2_list=h2_list,
        word_count=word_count,
        table_count=table_count,
        list_count=list_count,
        internal_link_count=internal_links,
        external_link_count=external_links,
        schema_types=schema_types,
        schema_count=len(schema_types),
        published_date=published_date,
        modified_date=modified_date,
        sitemap_lastmod=fetched.sitemap_lastmod,
        last_freshness_date=last_freshness_date,
        months_since_update=months_since_update,
        stale_years_found=stale_years,
        stale_year_in_title_or_h1=stale_year_in_title_or_h1,
        is_thin_content=word_count < thin_word_threshold,
        main_text=main_text[:120_000],
    )
