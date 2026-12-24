from langgraph.graph import StateGraph, START, END

from debagents.state import DebateState
from debagents.researcher import run_researcher
from debagents.fact_checker import run_fact_checker
from debagents.human_input import run_human_input
from debagents.runtime import instrument
from debagents.workflows import answer_question, classify_query, clarify_query, draft_answer, workflow

from debagents.agents import (
    run_proponent,
    run_opponent,
    run_moderator,
    run_judge
)


def increment_round(state: DebateState):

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


def build_graph(checkpointer):

    builder = StateGraph(DebateState)

    for node, handler in {
        "classifier": classify_query, "clarification": clarify_query,
        "researcher": run_researcher, "factual_draft": draft_answer, "answer": answer_question,
        "proponent": run_proponent, "opponent": run_opponent, "fact_checker": run_fact_checker,
        "moderator": run_moderator, "judge": run_judge,
    }.items():
        builder.add_node(node, instrument(node, handler))
    builder.add_node("increment_round", increment_round)
    builder.add_node("human_input", run_human_input)

    builder.add_edge(START, "classifier")
    builder.add_conditional_edges("classifier", workflow, {
        "clarification": "clarification", "factual": "researcher", "debate": "researcher",
    })
    builder.add_edge("clarification", "classifier")
    builder.add_conditional_edges("researcher", workflow, {
        "factual": "factual_draft", "debate": "proponent",
    })
    builder.add_edge("factual_draft", "fact_checker")
    builder.add_edge("proponent", "opponent")
    builder.add_edge("opponent", "fact_checker")
    builder.add_conditional_edges("fact_checker", workflow, {
        "factual": "answer", "debate": "increment_round",
    })
    builder.add_edge("increment_round", "moderator")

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
    builder.add_edge("answer", END)

    return builder.compile(
        checkpointer=checkpointer
    )
