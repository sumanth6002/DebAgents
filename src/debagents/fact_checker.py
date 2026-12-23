
from langchain_core.messages import SystemMessage, HumanMessage

from debagents.models import gemini
from debagents.prompts import FACT_CHECKER_PROMPT
from debagents.schemas import FactCheckReport
from debagents.state import DebateState

fact_checker_agent = gemini.with_structured_output(
    FactCheckReport
)

def run_fact_checker(state: DebateState):
    """Evaluate factual claims from the current debate round."""

    round_number = state["current_round"] + 1

    current_arguments = [
        argument
        for argument in state["arguments"]
        if argument.round_number == round_number
    ]

    report = fact_checker_agent.invoke([
        SystemMessage(content=FACT_CHECKER_PROMPT),

        HumanMessage(content=f"""
        Debate topic:
        {state['topic']}

        Context:
        {state['context']}

        Current round:
        {round_number}

        Arguments to verify:
        {current_arguments}

        Retrieved research sources:
        {state['research_sources']}

        Evaluate the important factual claims using only
        the supplied evidence.
        """)
    ])

    report.round_number = round_number

    allowed_urls = {
        source["url"]
        for source in state["research_sources"]
        if source.get("url")
    }

    for verification in report.verifications:

        verification.source_urls = [
            url
            for url in verification.source_urls
            if url in allowed_urls
        ]

        if (
            verification.verdict != "insufficient_evidence"
            and not verification.source_urls
        ):
            verification.verdict = "insufficient_evidence"

            verification.reasoning += (
                " No valid retrieved source was cited."
            )

    return {
        "fact_checks": [report]
    }