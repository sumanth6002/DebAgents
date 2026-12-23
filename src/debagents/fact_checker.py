import logging

from langchain_core.messages import (
    SystemMessage,
    HumanMessage
)

from debagents.models import gemini
from debagents.prompts import FACT_CHECKER_PROMPT
from debagents.schemas import FactCheckReport
from debagents.state import DebateState

from debagents.targeted_research import (
    search_missing_evidence
)

from debagents.evidence import quote_exists


logger = logging.getLogger(__name__)


fact_checker_agent = gemini.with_structured_output(
    FactCheckReport
)


def validate_report(
    report: FactCheckReport,
    sources: list[dict]
) -> FactCheckReport:

    source_index = {
        source["url"]: source
        for source in sources
        if source.get("url")
    }

    downgraded = 0

    for verification in report.verifications:

        valid_references = []

        for reference in verification.evidence_references:

            source = source_index.get(
                reference.source_url
            )

            if source is None:
                continue

            content = source.get("content") or ""

            if quote_exists(
                reference.quote,
                content
            ):

                valid_references.append(reference)

        verification.evidence_references = (
            valid_references
        )

        verification.source_urls = list(
            dict.fromkeys(
                reference.source_url
                for reference in valid_references
            )
        )

        if (
            verification.verdict
            != "insufficient_evidence"
            and not valid_references
        ):

            verification.verdict = (
                "insufficient_evidence"
            )

            verification.reasoning = (
                "The proposed evidence could not be "
                "validated against retrieved source text."
            )

            downgraded += 1

    counts = {}

    for verification in report.verifications:

        verdict = verification.verdict

        counts[verdict] = (
            counts.get(verdict, 0) + 1
        )

    report.summary = (
        f"Validated claim classifications: {counts}. "
        f"{downgraded} claims downgraded because "
        f"their evidence quotations could not be verified."
    )

    return report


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

        SystemMessage(
            content=FACT_CHECKER_PROMPT + """
            For every supported, contradicted or
            partially supported claim:

            Provide evidence_references containing
            the source URL and an exact verbatim
            quotation from the retrieved content.

            Do not paraphrase quotations.
            Do not invent or reconstruct missing text.

            A quotation must substantively support
            the specific claim being evaluated.

            If no suitable quotation exists, classify
            the claim as insufficient_evidence.

            Generate neutral search queries for
            insufficient or partially supported claims.
            """
        ),

        HumanMessage(content=f"""
        Debate topic:
        {state['topic']}

        Context:
        {state['context']}

        Current round:
        {round_number}

        Arguments:
        {current_arguments}

        Retrieved sources:
        {sources}

        Evaluate the factual claims using only
        the supplied evidence.
        """)
    ])

    report.round_number = round_number

    return validate_report(
        report,
        sources
    )


async def run_fact_checker(state: DebateState):

    sources = list(state["research_sources"])

    report = await verify_claims(
        state,
        sources
    )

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

            additional_sources = (
                await search_missing_evidence(
                    queries
                )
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

    if new_source_count:

        report = await verify_claims(
            state,
            sources
        )

    return {
        "fact_checks": [report],
        "research_sources": sources
    }