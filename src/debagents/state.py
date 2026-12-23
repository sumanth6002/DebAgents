
from typing import Annotated, TypedDict, Literal
import operator

from langchain_core.messages import AnyMessage
from langgraph.graph.message import add_messages

from debagents.schemas import DebateArgument, DebateVerdict, ModeratorDecision, FactCheckReport

from typing import Any

class DebateState(TypedDict):
    # Original debate information
    topic: str
    context: str

    # Debate progress
    current_round: int
    max_rounds: int

    # Conversation history
    messages: Annotated[list[AnyMessage], add_messages]

    # Arguments collected from participating agents
    arguments: Annotated[list[DebateArgument], operator.add]

    # Final assessment
    verdict: DebateVerdict | None

    # Execution status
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

    fact_checks: Annotated[list[FactCheckReport], operator.add]

def create_initial_state(
    topic: str,
    context: str = "",
    max_rounds: int = 3
) -> DebateState:

    return {
        "topic": topic,
        "context": context,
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
        "fact_checks": []
    }
