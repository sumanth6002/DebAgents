import asyncio

from debagents.targeted_research import search_missing_evidence


async def main():

    sources = await search_missing_evidence([
        "IEA nuclear energy construction costs",
        "IAEA nuclear power safety statistics"
    ])

    assert sources, "No additional evidence retrieved"

    for source in sources:

        assert source.get("url")

        print(source.get("title", "Untitled"))
        print(source["url"])
        print()

    print("Targeted research test passed.")


if __name__ == "__main__":
    asyncio.run(main())