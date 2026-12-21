
from langchain_core.messages import SystemMessage, HumanMessage, AIMessage

from debagents.models import gemini, groq

from debagents.prompts import (
    MODERATOR_PROMPT,
    PROPONENT_PROMPT,
    OPPONENT_PROMPT,
    JUDGE_PROMPT,
)

from debagents.schemas import (
    DebateArgument,
    DebateVerdict,
    ModeratorDecision,
)


# Structured-output agents
proponent_agent = gemini.with_structured_output(DebateArgument)
opponent_agent = groq.with_structured_output(DebateArgument)
judge_agent = gemini.with_structured_output(DebateVerdict)
moderator_agent = gemini.with_structured_output(ModeratorDecision)


def run_proponent(state: dict):
    """Generate an argument supporting the proposition."""

    response = proponent_agent.invoke([
        SystemMessage(content=PROPONENT_PROMPT),
        HumanMessage(content=f"""
        Debate topic: {state['topic']}
        Context: {state['context']}
        Current round: {state['current_round'] + 1}

        Previous arguments:
        {state['arguments']}

        Moderator's previous decision:
        {state['moderator_decision']}

        Address any unresolved issues identified by the
        Moderator and present your next supporting argument.
        """)
    ])

    response.round_number = state["current_round"] + 1
    response.speaker = "Proponent"
    response.position = "support"

    return {
        "arguments": [response],
        "messages": [
            AIMessage(
                content=response.claim,
                name="proponent"
            )
        ]
    }


def run_opponent(state: dict):
    """Generate an argument opposing the proposition."""

    response = opponent_agent.invoke([
        SystemMessage(content=OPPONENT_PROMPT),
        HumanMessage(content=f"""
        Debate topic: {state['topic']}
        Context: {state['context']}
        Current round: {state['current_round'] + 1}

        Previous arguments:
        {state['arguments']}

        Moderator's previous decision:
        {state['moderator_decision']}

        Address any unresolved issues identified by the
        Moderator, challenge the previous arguments and
        present your strongest opposing argument.
        """)
    ])

    response.round_number = state["current_round"] + 1
    response.speaker = "Opponent"
    response.position = "oppose"

    return {
        "arguments": [response],
        "messages": [
            AIMessage(
                content=response.claim,
                name="opponent"
            )
        ]
    }


def run_moderator(state: dict):
    """Evaluate debate progress and decide whether to continue."""

    response = moderator_agent.invoke([
        SystemMessage(content=MODERATOR_PROMPT),
        HumanMessage(content=f"""
        Debate topic: {state['topic']}
        Context: {state['context']}

        Completed rounds: {state['current_round']}
        Maximum rounds: {state['max_rounds']}

        Arguments so far:
        {state['arguments']}

        Decide whether another round would meaningfully
        improve the debate.

        Continue if important arguments remain unanswered.

        Finish if further discussion would be repetitive
        or unlikely to improve the conclusion.

        Identify unresolved issues and specify what the
        next round should focus on.
        """)
    ])

    return {
        "moderator_decision": response
    }


def run_judge(state: dict):
    """Evaluate the complete debate."""

    response = judge_agent.invoke([
        SystemMessage(content=JUDGE_PROMPT),
        HumanMessage(content=f"""
        Debate topic: {state['topic']}
        Context: {state['context']}

        Complete debate:
        {state['arguments']}

        Evaluate both sides and produce the final verdict.
        Treat unverified evidence as unsupported claims.
        """)
    ])

    return {
        "verdict": response,
        "status": "completed"
    }
