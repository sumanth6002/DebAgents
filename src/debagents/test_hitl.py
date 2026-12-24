from typing import TypedDict

from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import interrupt, Command


class CounterState(TypedDict):
    counter: int
    feedback: str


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


def main():

    builder = StateGraph(CounterState)

    builder.add_node("increment", increment)
    builder.add_node("human", human_node)

    builder.add_edge(START, "increment")
    builder.add_edge("increment", "human")
    builder.add_edge("human", END)

    graph = builder.compile(
        checkpointer=InMemorySaver()
    )

    config = {
        "configurable": {
            "thread_id": "hitl-test"
        }
    }

    result = graph.invoke(
        {
            "counter": 0,
            "feedback": ""
        },
        config=config
    )

    assert "__interrupt__" in result

    snapshot = graph.get_state(config)

    assert snapshot.values["counter"] == 1
    assert "human" in snapshot.next

    print("Graph interruption passed.")
    print("Checkpoint preservation passed.")

    result = graph.invoke(
        Command(
            resume={
                "feedback": "Focus on safety"
            }
        ),
        config=config
    )

    assert result["counter"] == 1
    assert result["feedback"] == "Focus on safety"
    assert not graph.get_state(config).next

    print("Graph resumption passed.")
    print("Previous node was not repeated.")
    print("All HITL tests passed.")


def test_human_interrupt():
    main()


if __name__ == "__main__":
    main()