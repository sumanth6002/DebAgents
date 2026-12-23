from langgraph.types import interrupt

from debagents.state import DebateState


def run_human_input(state: DebateState):
    """Pause the debate and request human intervention."""

    decision = state["moderator_decision"]

    response = interrupt({
        "round": state["current_round"],
        "max_rounds": state["max_rounds"],
        "recommendation": decision.decision,
        "reasoning": decision.reasoning,
        "next_focus": decision.next_round_focus
    })

    action = response.get("action", "continue")
    feedback = response.get("feedback", "").strip()

    if action not in ("continue", "redirect", "finish"):
        raise ValueError("Invalid human intervention action")

    context = state["context"]

    if action == "redirect" and feedback:
        context += (
            f"\nUser intervention after round "
            f"{state['current_round']}: {feedback}"
        )

    return {
        "human_action": action,
        "moderator_feedback": feedback,
        "context": context,
        "status": "in_progress"
    }