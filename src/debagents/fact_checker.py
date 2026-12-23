import logging

from langchain_core.messages import SystemMessage, HumanMessage

from debagents.models import gemini
from debagents.prompts import FACT_CHECKER_PROMPT
from debagents.schemas import FactCheckReport
from debagents.state import DebateState
from debagents.targeted_research import search_missing_evidence


logger = logging.getLogger(__name__)

fact_checker_agent = gemini.with_structured_output(
    FactCheckReport
)


async def verify_claims(
    state: DebateState,
    sources: list[dict]
) -> FactCheckReport:

    round_number = state["current_round"] + 1

    current_arguments = [
        argument
        for argument in state["arguments"]
        if argument.round_number == round_number
    ]

    report = await fact_checker_agent.ainvoke([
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
        {sources}

        Evaluate the important factual claims using only
        the supplied evidence.
        """)
    ])

    report.round_number = round_number

    allowed_urls = {
        source["url"]
        for source in sources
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

    return report


async def run_fact_checker(state: DebateState):
    """Verify claims and investigate missing evidence."""

    sources = list(state["research_sources"])

    report = await verify_claims(state, sources)

    queries = [
        verification.search_query or verification.claim
        for verification in report.verifications
        if verification.verdict in (
            "insufficient_evidence",
            "partially_supported"
        )
    ]

    additional_sources = []

    if queries:

        try:
            additional_sources = await search_missing_evidence(
                queries
            )

        except Exception as error:
            logger.warning(
                "Additional research unavailable: %s",
                error
            )

    seen_urls = {
        source["url"]
        for source in sources
        if source.get("url")
    }

    new_source_count = 0

    for source in additional_sources:

        url = source.get("url")

        if url and url not in seen_urls:

            sources.append(source)
            seen_urls.add(url)

            new_source_count += 1

    if new_source_count > 0:

        report = await verify_claims(
            state,
            sources
        )

    return {
        "fact_checks": [report],
        "research_sources": sources
    }