import sys

from langchain_mcp_adapters.client import MultiServerMCPClient


def create_mcp_client() -> MultiServerMCPClient:
    """Configure the MCP servers available to DebAgents."""

    return MultiServerMCPClient(
        {
            "research": {
                "command": sys.executable,
                "args": [
                    "-m",
                    "debagents.mcp_server"
                ],
                "transport": "stdio"
            }
        }
    )


async def load_mcp_tools():
    """Discover and load available MCP tools."""

    client = create_mcp_client()

    return await client.get_tools() #The return value is a list of LangChain tool objects.