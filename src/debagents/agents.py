
from langchain_core.messages import SystemMessage, HumanMessage, AIMessage

from debagents.models import gemini, groq

from debagents.prompts import (
    MODERATOR_PROMPT,
    PROPONENT_PROMPT,
    OPPONENT_PROMPT,
    JUDGE_PROMPT,
)

from debagents.schemas import DebateArgument, DebateVerdict


# Structured-output agents
proponent_agent = gemini.with_structured_output(DebateArgument)
opponent_agent = groq.with_structured_output(DebateArgument)
judge_agent = gemini.with_structured_output(DebateVerdict)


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

        Present your next supporting argument.
        """)
    ])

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

        Challenge the previous arguments and present
        your strongest opposing argument.
        """)
    ])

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

    response = gemini.invoke([
        SystemMessage(content=MODERATOR_PROMPT),
        HumanMessage(content=f"""
        Debate topic: {state['topic']}

        Current round: {state['current_round']}
        Maximum rounds: {state['max_rounds']}

        Arguments so far:
        {state['arguments']}

        Decide whether another debate round is necessary.
        """)
    ])

    return {"moderator_feedback": response.text}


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
        """)
    ])

    return {
        "verdict": response,
        "status": "completed"
    }
