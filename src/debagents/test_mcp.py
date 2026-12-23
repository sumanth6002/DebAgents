import asyncio

from debagents.mcp_client import load_mcp_tools


async def main():
    tools = await load_mcp_tools()

    print("\n===== DISCOVERED MCP TOOLS =====\n")

    for tool in tools:
        print("Name:", tool.name)
        print("Description:", tool.description)
        print("Arguments:", tool.args)
        print()

    search_tool = next(
        tool for tool in tools
        if tool.name == "search_web"
    )

    print("\n===== MCP TOOL EXECUTION =====\n")

    result = await search_tool.ainvoke(
        {
            "query": "Benefits and risks of nuclear energy"
        }
    )

    print(result)

    assert result, "MCP tool returned an empty result"

    print("\n===== MCP TEST PASSED =====")


if __name__ == "__main__":
    asyncio.run(main())