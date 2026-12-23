import json

from mcp.server.fastmcp import FastMCP

from debagents.tools import web_search


mcp = FastMCP("DebAgents Research Server")


@mcp.tool()
async def search_web(query: str) -> str:
    """Search the web for evidence and return relevant sources."""

    result = await web_search.ainvoke({"query": query})

    return json.dumps(result)


if __name__ == "__main__":
    mcp.run(transport="stdio")