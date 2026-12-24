import operator
from typing import Annotated, TypedDict, Literal, Any

from langchain_core.messages import AnyMessage
from langgraph.graph.message import add_messages

from debagents.schemas import (
    DebateArgument,
    DebateVerdict,
    ModeratorDecision,
    FactCheckReport, AtomicClaim, QueryClassification, FactualDraft, FactualAnswer
)


class DebateState(TypedDict):

    topic: str
    context: str
    classification: QueryClassification | None
    claims: list[AtomicClaim]
    factual_draft: FactualDraft | None
    answer: FactualAnswer | None
    telemetry: Annotated[list[dict[str, Any]], operator.add]

    current_round: int
    max_rounds: int

    messages: Annotated[list[AnyMessage], add_messages]

    arguments: Annotated[
        list[DebateArgument],
        operator.add
    ]

    verdict: DebateVerdict | None

    status: Literal[
        "pending",
        "in_progress",
        "completed",
        "needs_input"
    ]

    moderator_feedback: str
    moderator_decision: ModeratorDecision | None

    research_findings: str
    research_sources: list[dict[str, Any]]

    fact_checks: Annotated[
        list[FactCheckReport],
        operator.add
    ]

    human_action: Literal[
        "continue",
        "redirect",
        "finish"
    ] | None

    human_intervention_enabled: bool


def create_initial_state(
    topic: str,
    context: str = "",
    max_rounds: int = 3,
    human_intervention_enabled: bool = True
) -> DebateState:

    return {
        "topic": topic,
        "context": context,
        "classification": None,
        "claims": [],
        "factual_draft": None,
        "answer": None,
        "telemetry": [],
        "current_round": 0,
        "max_rounds": max_rounds,
        "messages": [],
        "arguments": [],
        "verdict": None,
        "status": "pending",
        "moderator_feedback": "",
        "moderator_decision": None,
        "research_findings": "",
        "research_sources": [],
        "fact_checks": [],
        "human_action": None,
        "human_intervention_enabled":
            human_intervention_enabled
    }
