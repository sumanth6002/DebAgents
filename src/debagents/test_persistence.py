import asyncio

from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TypedDict

from langgraph.graph import StateGraph, START, END
from langgraph.types import interrupt, Command

from debagents.storage import open_checkpointer
from debagents.schemas import DebateArgument


class CounterState(TypedDict):

    counter: int
    feedback: str
    argument: DebateArgument


def increment(state: CounterState):

    return {
        "counter": state["counter"] + 1
    }


def human_node(state: CounterState):

    response = interrupt({
        "counter": state["counter"]
    })

    return {
        "feedback": response["feedback"]
    }


def build_test_graph(checkpointer):

    builder = StateGraph(CounterState)

    builder.add_node("increment", increment)
    builder.add_node("human", human_node)

    builder.add_edge(START, "increment")
    builder.add_edge("increment", "human")
    builder.add_edge("human", END)

    return builder.compile(
        checkpointer=checkpointer
    )


async def main():

    with TemporaryDirectory() as directory:

        database = Path(directory) / "test.db"

        config = {
            "configurable": {
                "thread_id": "persistence-test"
            }
        }

        argument = DebateArgument(
            speaker="Proponent",
            position="support",
            claim="Test claim",
            reasoning="Test reasoning",
            round_number=1,
            confidence=0.8
        )

        async with open_checkpointer(
            database
        ) as checkpointer:

            graph = build_test_graph(checkpointer)

            result = await graph.ainvoke(
                {
                    "counter": 0,
                    "feedback": "",
                    "argument": argument
                },
                config=config
            )

            assert "__interrupt__" in result

            print("Interruption saved to SQLite.")

        # Original connection is closed.
        # Open a new connection to the same database.

        async with open_checkpointer(
            database
        ) as checkpointer:

            graph = build_test_graph(checkpointer)

            snapshot = await graph.aget_state(
                config
            )

            assert snapshot.values["counter"] == 1

            assert isinstance(
                snapshot.values["argument"],
                DebateArgument
            )

            print("Checkpoint restored.")
            print("Pydantic deserialization passed.")

            result = await graph.ainvoke(
                Command(
                    resume={
                        "feedback": "Resume test"
                    }
                ),
                config=config
            )

            assert result["counter"] == 1

            assert result["feedback"] == "Resume test"

            snapshot = await graph.aget_state(
                config
            )

            assert not snapshot.next

            print("Persistent resumption passed.")
            print("All persistence tests passed.")


def test_checkpoint_roundtrip():
    asyncio.run(main())


if __name__ == "__main__":

    asyncio.run(main())