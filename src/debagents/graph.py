from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import InMemorySaver

from debagents.state import DebateState
from debagents.researcher import run_researcher
from debagents.fact_checker import run_fact_checker
from debagents.human_input import run_human_input

from debagents.agents import (
    run_proponent,
    run_opponent,
    run_moderator,
    run_judge
)


def increment_round(state: DebateState):
    """Increment the completed debate round."""

    return {
        "current_round": state["current_round"] + 1,
        "status": "in_progress",
        "human_action": None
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


def route_after_moderator(state: DebateState):

    if state["current_round"] >= state["max_rounds"]:
        return "judge"

    if state["human_intervention_enabled"]:
        return "human_input"

    if should_continue(state) == "finish":
        return "judge"

    return "proponent"


def route_after_human(state: DebateState):

    if state["current_round"] >= state["max_rounds"]:
        return "judge"

    if state["human_action"] == "finish":
        return "judge"

    return "proponent"


builder = StateGraph(DebateState)


# Register nodes

builder.add_node("researcher", run_researcher)
builder.add_node("proponent", run_proponent)
builder.add_node("opponent", run_opponent)
builder.add_node("fact_checker", run_fact_checker)
builder.add_node("increment_round", increment_round)
builder.add_node("moderator", run_moderator)
builder.add_node("human_input", run_human_input)
builder.add_node("judge", run_judge)


# Main execution flow

builder.add_edge(START, "researcher")
builder.add_edge("researcher", "proponent")
builder.add_edge("proponent", "opponent")
builder.add_edge("opponent", "fact_checker")
builder.add_edge("fact_checker", "increment_round")
builder.add_edge("increment_round", "moderator")


# Conditional routing

builder.add_conditional_edges(
    "moderator",
    route_after_moderator,
    {
        "human_input": "human_input",
        "proponent": "proponent",
        "judge": "judge"
    }
)

builder.add_conditional_edges(
    "human_input",
    route_after_human,
    {
        "proponent": "proponent",
        "judge": "judge"
    }
)

builder.add_edge("judge", END)


# Checkpointing

checkpointer = InMemorySaver()

debate_graph = builder.compile(
    checkpointer=checkpointer
)