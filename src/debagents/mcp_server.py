from mcp.server.fastmcp import FastMCP

from debagents.tools import web_search

mcp = FastMCP("Debagents Research Server")

@mcp.tool() #A decorator that registers search_web as an MCP tool.
def search_web(query: str) -> dict:
    """Search the web for evidence and return relevant sources."""

    return web_search.invoke({"query":query})

if __name__ == "__main__":
    mcp.run(transport="stdio")