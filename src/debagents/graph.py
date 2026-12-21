
from langgraph.graph import StateGraph, START, END

from debagents.state import DebateState
from debagents.agents import (
    run_proponent,
    run_opponent,
    run_moderator,
    run_judge,
)


def increment_round(state: DebateState):
    """Increment the completed debate round."""

    return {
        "current_round": state["current_round"] + 1,
        "status": "in_progress"
    }

def should_continue(state: DebateState):

    if state["current_round"] >= state["max_rounds"]:
        return "finish"

    if state["current_round"] < 2:
        return "continue"

    decision = state["moderator_decision"]

    if decision is not None:
        return decision.decision

    return "continue"

builder = StateGraph(DebateState)

# Register nodes
builder.add_node("proponent", run_proponent)
builder.add_node("opponent", run_opponent)
builder.add_node("increment_round", increment_round)
builder.add_node("moderator", run_moderator)
builder.add_node("judge", run_judge)

# Define execution flow
builder.add_edge(START, "proponent")
builder.add_edge("proponent", "opponent")
builder.add_edge("opponent", "increment_round")
builder.add_edge("increment_round", "moderator")

# Conditional routing
builder.add_conditional_edges(
    "moderator",
    should_continue,
    {
        "continue": "proponent",
        "finish": "judge"
    }
)

builder.add_edge("judge", END)

# Compile the graph
debate_graph = builder.compile()
