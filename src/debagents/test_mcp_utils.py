import json

from debagents.mcp_utils import extract_sources


source = {
    "title": "Example",
    "url": "https://example.com",
    "content": "Example evidence"
}

payload = {
    "results": [source]
}

assert extract_sources(payload) == [source]

assert extract_sources(
    json.dumps(payload)
) == [source]

assert extract_sources([
    {
        "type": "text",
        "text": json.dumps(payload)
    }
]) == [source]

assert extract_sources("Invalid JSON") == []

assert extract_sources({}) == []

assert extract_sources({
    "results": [{"title": "Missing URL"}]
}) == []

print("All MCP normalization tests passed.")