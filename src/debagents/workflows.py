import re

from langgraph.types import interrupt

from debagents.evidence import canonical_url, classify_source

from debagents.models import gemini, groq
from debagents.retrieval import retrieve, thread_key
from debagents.runtime import structured
from debagents.schemas import FactualAnswer, FactualDraft, QueryClassification

OFFICIAL_CATEGORIES = {"institutional", "government", "official_corporate"}
OFFICIAL_ATTRIBUTION = re.compile(
    r"\b(?:official|primary)\s+(?:sources?|documents?|datasets?|data|specifications?|statistics|figures|records)\b"
    r"|\b(?:from|according to|published by)\s+(?:the\s+)?(?:world bank|imf|oecd|airbus|boeing|iea|iaea)\b",
    re.IGNORECASE,
)


def workflow(state):
    choice = state.get("classification")
    return choice.kind if choice else "debate"


def query_context(state):
    choice = state.get("classification")
    return {"query": state["topic"], "context": state.get("context", ""),
            "assumptions": choice.assumptions if choice else []}


async def classify_query(state, config):
    choice = await structured(
        groq, QueryClassification,
        """Route this inquiry. Use factual for empirically answerable questions, including
        comparisons, measurements, definitions and factual yes/no questions. Name ordinary
        approximations as assumptions. Use debate for proposals, trade-offs, or interpretations
        with genuine competing positions. Use clarification when a missing metric, scope, time
        period or entity materially changes the result. For example, ask what measure of wealth
        matters when someone asks for the richest country without criteria. If clarification was
        supplied use it or state a reasonable remaining assumption. Explain the route briefly.
        Do not answer the query yet.""",
        query_context(state),
    )
    return {"classification": choice, "status": "in_progress"}


async def clarify_query(state, config):
    choice = state["classification"]
    response = interrupt({
        "kind": "clarification", "question": choice.question,
        "reasoning": choice.reasoning, "missing_criteria": choice.missing_criteria,
    })
    feedback = response.get("feedback", "").strip()
    if response.get("action") != "clarify" or not feedback:
        raise ValueError("Clarification requires an answer.")
    return {"context": f"{state['context']}\nUser clarification: {feedback}".strip()}


async def draft_answer(state, config):
    evidence, = await retrieve(thread_key(config), state["research_sources"], [state["topic"]], limit=7)
    draft = await structured(
        gemini, FactualDraft,
        """List the distinct, atomic empirical findings needed to answer the question.
        Use retrieved evidence and name qualifiers, units, dates and entities precisely.
        Each finding must make one checkable assertion. Leave the list empty if the evidence
        provides no useful factual leads. A later step independently verifies these findings.""",
        {**query_context(state), "evidence": evidence},
    )
    return {"factual_draft": draft}


def ground_answer(answer, verified):
    by_id = {item.claim_id: item for item in verified if item.claim_id}
    used = [by_id[key] for key in dict.fromkeys(answer.claim_ids) if key in by_id]
    answer.claim_ids = [item.claim_id for item in used]
    has_official_basis = all(
        any(classify_source(ref.source_url) in OFFICIAL_CATEGORIES for ref in item.evidence_references)
        for item in used
    )
    if not used or not has_official_basis and any(
        OFFICIAL_ATTRIBUTION.search(text) for text in [answer.summary, *answer.limitations]
    ):
        return FactualAnswer(
            summary="The available evidence is summarized in the assessed findings below.",
            claim_ids=answer.claim_ids or list(by_id),
            limitations=["The source links identify the retrieved publishers. Some findings may rely on secondary reporting."],
        )
    return answer


async def answer_question(state, config):
    checks = [item for report in state["fact_checks"] for item in report.verifications]
    grounded = [item for item in checks if item.verdict in {"supported", "partially_supported", "contradicted"}
                and item.evidence_references]
    if not grounded:
        answer = FactualAnswer(summary="The retrieved evidence did not establish an answer.",
                               limitations=["Review the fact-checks for unresolved findings or refine the query."])
    else:
        sources = {canonical_url(source["url"]): source for source in state["research_sources"]}
        evidence = [
            {
                **item.model_dump(exclude={"search_query", "source_urls", "evidence_references", "rejected_source_urls"}),
                "references": [
                    {**ref.model_dump(), "title": sources.get(canonical_url(ref.source_url), {}).get("title"),
                     "source_category": classify_source(ref.source_url)}
                    for ref in item.evidence_references
                ],
            }
            for item in grounded
        ]
        answer = await structured(
            groq, FactualAnswer,
            """Answer the question with the supplied claim verifications. State direct supported
            conclusions, relevant qualifications and units. Treat contradicted claims as
            contradicted and partially supported claims as uncertain. Leave unsupported details
            out of affirmative statements and explain what remains unresolved. Supply only
            the IDs of verifications you used. Represent provenance by the actual linked
            publisher. If a secondary source reports official data, describe it as secondary
            reporting. Do not claim you independently checked an official dataset unless the
            corresponding official publisher's excerpt was actually retrieved.""",
            {**query_context(state), "verified_claims": evidence,
             "unverified": [item.claim for item in checks if item.verdict == "insufficient_evidence"]},
        )
        answer = ground_answer(answer, grounded)
    return {"answer": answer, "status": "completed"}
