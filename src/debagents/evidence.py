import re
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from debagents.schemas import CitationIssue

URL_PATTERN = re.compile(r"https?://[^\s<>\]\)\"']+")
TRACKING = {"fbclid", "gclid", "mc_cid", "mc_eid"}
SOURCE_DOMAINS = {
    "institutional": ("who.int", "un.org", "oecd.org", "worldbank.org", "iea.org", "ipcc.ch", "unesco.org", "imf.org", "iaea.org", "iso.org"),
    "academic": ("nature.com", "science.org", "doi.org", "arxiv.org", "jstor.org", "thelancet.com", "bmj.com", "pnas.org"),
    "official_corporate": ("airbus.com", "boeing.com", "toyota.com", "ford.com", "honda.com", "volkswagen.com", "hyundai.com", "kia.com"),
    "news": ("reuters.com", "apnews.com", "bbc.com", "bbc.co.uk", "nytimes.com", "theguardian.com", "ft.com", "npr.org"),
    "social_media": ("reddit.com", "tiktok.com", "instagram.com", "facebook.com", "x.com", "twitter.com", "youtube.com", "linkedin.com"),
    "commercial": ("amazon.com", "ebay.com", "alibaba.com", "marketwatch.com", "statista.com", "forbes.com", "cars.com"),
}
SOURCE_QUALITY = {
    "government": 1.0, "institutional": .95, "academic": .95, "official_corporate": .85,
    "news": .55, "commercial": .35, "unknown": .25, "social_media": .1,
}


def extract_urls(text):
    return [url.rstrip(".,;:!") for url in URL_PATTERN.findall(text)]


def canonical_url(url):
    if not isinstance(url, str):
        return None
    try:
        parts = urlsplit(url)
        if parts.scheme not in ("http", "https") or not parts.hostname or parts.username or parts.password:
            return None
        port = parts.port
    except ValueError:
        return None
    host = parts.hostname.rstrip(".").lower()
    host = f"[{host}]" if ":" in host else host
    if port and (parts.scheme, port) not in {("http", 80), ("https", 443)}:
        host = f"{host}:{port}"
    query = [(key, value) for key, value in parse_qsl(parts.query, keep_blank_values=True)
             if not key.lower().startswith("utm_") and key.lower() not in TRACKING]
    return urlunsplit((parts.scheme, host, parts.path or "/", urlencode(query), ""))


def classify_source(url):
    safe = canonical_url(url)
    host = urlsplit(safe).hostname if safe else ""
    if re.search(r"\.(?:gov|gouv|gob|gv)(?:\.[a-z]{2})?$", host) or host.endswith(".europa.eu"):
        return "government"
    if re.search(r"\.(?:edu|ac)(?:\.[a-z]{2})?$", host):
        return "academic"
    for category, domains in SOURCE_DOMAINS.items():
        if any(host == domain or host.endswith("." + domain) for domain in domains):
            return category
    return "unknown"


def retrieved_texts(source):
    texts = [source.get("content"), source.get("raw_content"), *source.get("retrieved_excerpts", [])]
    return list(dict.fromkeys(text for text in texts if isinstance(text, str) and text.strip()))


def merge_sources(*groups):
    sources = {}
    for group in groups:
        for source in group:
            key = canonical_url(source.get("url"))
            if not key:
                continue
            if key not in sources:
                category = classify_source(key)
                sources[key] = {**source, "category": category, "quality_signal": SOURCE_QUALITY[category]}
            else:
                saved = sources[key]
                existing = retrieved_texts(saved)
                extra = [text for text in retrieved_texts(source) if text not in existing]
                if extra:
                    saved["retrieved_excerpts"] = [*saved.get("retrieved_excerpts", []), *extra]
    return list(sources.values())


def normalize_text(text):
    return " ".join(text.casefold().split())


def exact_quote(quote, content):
    words = quote.split()
    if len(" ".join(words)) < 20:
        return None
    match = re.search(r"\s+".join(map(re.escape, words)), content, re.IGNORECASE)
    return match.group() if match else None


def quote_exists(quote, content):
    return exact_quote(quote, content) is not None


def citation_issues(argument, sources):
    known = {canonical_url(source["url"]) for source in sources}
    issues = []
    for statement in argument.evidence:
        urls = extract_urls(statement)
        if not urls:
            issues.append(CitationIssue(kind="missing", evidence=statement))
        for url in urls:
            if canonical_url(url) not in known:
                issues.append(CitationIssue(kind="unknown", evidence=statement, url=url))
    return issues


def audit_evidence(state):
    source_index = {canonical_url(source["url"]): source for source in merge_sources(state.get("research_sources", []))}
    source_categories = {}
    for source in source_index.values():
        category = source["category"]
        source_categories[category] = source_categories.get(category, 0) + 1
    total_urls = valid_urls = missing = entries = with_valid = 0
    unknown = []
    for argument in state.get("arguments", []):
        for statement in argument.evidence:
            entries += 1
            urls = extract_urls(statement)
            total_urls += len(urls)
            missing += not urls
            valid = [url for url in urls if canonical_url(url) in source_index]
            with_valid += bool(valid)
            valid_urls += len(valid)
            unknown.extend(url for url in urls if canonical_url(url) not in source_index)
    source_count = len(source_index)
    return {
        "total_sources": source_count,
        "source_categories": source_categories,
        "source_quality_signal": (
            sum(source["quality_signal"] for source in source_index.values()) / source_count if source_count else None
        ),
        "total_argument_citations": total_urls,
        "valid_argument_citations": valid_urls,
        "unknown_argument_citations": list(dict.fromkeys(unknown)),
        "citation_validity_rate": valid_urls / total_urls if total_urls else None,
        "citation_completeness_rate": with_valid / entries if entries else None,
        "evidence_statement_count": entries,
        "cited_evidence_statement_count": with_valid,
        "missing_citation_count": missing,
    }
