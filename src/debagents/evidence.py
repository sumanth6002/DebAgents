import re

from urllib.parse import urlparse


URL_PATTERN = re.compile(
    r"https?://[^\s<>\]\)\"']+"
)


def extract_urls(text: str) -> list[str]:

    return [
        url.rstrip(".,;")
        for url in URL_PATTERN.findall(text)
    ]


def normalize_text(text: str) -> str:

    return " ".join(text.casefold().split())


def quote_exists(quote: str, content: str) -> bool:

    quote = normalize_text(quote)
    content = normalize_text(content)

    return len(quote) >= 20 and quote in content


def classify_source(url: str) -> str:

    domain = (
        urlparse(url).hostname or ""
    ).lower()

    institutional_domains = (
        "who.int",
        "un.org",
        "oecd.org",
        "worldbank.org",
        "iea.org",
        "ipcc.ch",
        "unesco.org"
    )

    if domain.endswith((".gov", ".gov.in", ".gov.uk")):
        return "government"

    if domain.endswith((".edu", ".ac.uk", ".ac.in")):
        return "academic"

    if any(
        domain == item
        or domain.endswith("." + item)
        for item in institutional_domains
    ):
        return "institutional"

    return "unclassified"


def audit_evidence(state: dict) -> dict:

    sources = state.get("research_sources", [])

    source_index = {
        source["url"]: source
        for source in sources
        if source.get("url")
    }

    source_categories = {}

    for url in source_index:

        category = classify_source(url)

        source_categories[category] = (
            source_categories.get(category, 0) + 1
        )

    cited_urls = []

    for argument in state.get("arguments", []):

        for evidence in argument.evidence:

            cited_urls.extend(
                extract_urls(evidence)
            )

    valid_citations = [
        url for url in cited_urls
        if url in source_index
    ]

    unknown_citations = [
        url for url in cited_urls
        if url not in source_index
    ]

    citation_count = len(cited_urls)

    return {
        "total_sources": len(source_index),

        "source_categories": source_categories,

        "total_argument_citations": citation_count,

        "valid_argument_citations": len(
            valid_citations
        ),

        "unknown_argument_citations": list(
            dict.fromkeys(unknown_citations)
        ),

        "citation_validity_rate": (
            len(valid_citations) / citation_count
            if citation_count else None
        )
    }