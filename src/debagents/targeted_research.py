import asyncio
import logging

from debagents.mcp_client import load_mcp_tools
from debagents.mcp_utils import extract_sources

logger = logging.getLogger(__name__)

MAX_TARGETED_SEARCHES = 2 # max 2 searches per round


async def search_missing_evidence(
    queries: list[str]
) -> list[dict]:
    """Retrieve additional evidence for unresolved claims."""

    queries = list(
        dict.fromkeys(
            query.strip()
            for query in queries
            if query.strip()
        )
    )[:MAX_TARGETED_SEARCHES]

    if not queries:
        return []

    tools = await load_mcp_tools()

    search_tool = next(
        (
            tool for tool in tools
            if tool.name == "search_web"
        ),
        None
    )

    if search_tool is None:
        raise RuntimeError("MCP search tool unavailable")

    results = await asyncio.gather(
        *[
            search_tool.ainvoke({"query": query})
            for query in queries
        ],
        return_exceptions=True
    )

    sources = []

    for result in results:

        if isinstance(result, BaseException):
            logger.warning(
                "Targeted search failed: %s",
                result
            )
            continue

        sources.extend(extract_sources(result))

    return sources