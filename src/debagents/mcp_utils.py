import json


def extract_sources(content) -> list[dict]:
    """Extract search sources from MCP tool responses."""

    if isinstance(content, str):
        try:
            return extract_sources(json.loads(content))
        except json.JSONDecodeError:
            return []

    if isinstance(content, list):
        sources = []

        for item in content:
            sources.extend(extract_sources(item))

        return sources

    if isinstance(content, dict):

        if "results" in content:
            results = content["results"]

            if isinstance(results, list):
                return [
                    source
                    for source in results
                    if isinstance(source, dict)
                    and source.get("url")
                ]

        if "text" in content:
            return extract_sources(content["text"])

    return []