import asyncio
import logging

from debagents.mcp_client import load_mcp_tools
from debagents.mcp_utils import extract_sources
from debagents.runtime import ExecutionError, emit, track

logger = logging.getLogger(__name__)
MAX_TARGETED_SEARCHES = 2


async def search_evidence(queries, *, limit):
    queries = list(dict.fromkeys(query.strip()[:350] for query in queries if query.strip()))[:limit]
    if not queries:
        return []
    try:
        async with asyncio.timeout(12):
            tools = await load_mcp_tools()
    except Exception as error:
        raise ExecutionError("Could not connect to the MCP research service. Check its configuration and recover the session.") from error
    tool = next((tool for tool in tools if tool.name == "search_web"), None)
    if tool is None:
        raise ExecutionError("The MCP research service has no web search tool.")

    async def search(query):
        emit("activity", phase="search", message="Searching for evidence through MCP")
        track("tool_calls")
        async with asyncio.timeout(22):
            return await tool.ainvoke({"query": query})

    results = await asyncio.gather(*(search(query) for query in queries), return_exceptions=True)
    if all(isinstance(result, BaseException) for result in results):
        raise ExecutionError("All MCP searches failed. Check the search provider or recover the session later.")
    sources = []
    for result in results:
        if isinstance(result, BaseException):
            logger.warning("MCP search failed (%s).", type(result).__name__)
        else:
            sources.extend(extract_sources(result))
    return sources


async def search_missing_evidence(queries):
    return await search_evidence(queries, limit=MAX_TARGETED_SEARCHES)
