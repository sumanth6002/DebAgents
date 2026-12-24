from pydantic import BaseModel, Field

from debagents.evidence import merge_sources
from debagents.models import gemini
from debagents.retrieval import retrieve, terms, thread_key
from debagents.runtime import emit, structured
from debagents.targeted_research import search_evidence
from debagents.workflows import query_context, workflow


class SearchPlan(BaseModel):
    queries: list[str] = Field(min_length=1, max_length=3)


class ResearchSynthesis(BaseModel):
    findings: str


def prioritize_primary_queries(state, queries):
    named_domains = {"world bank": "data.worldbank.org", "imf": "imf.org",
                     "airbus": "airbus.com", "iea": "iea.org", "iaea": "iaea.org"}
    text = f"{state['topic']} {state.get('context', '')}"
    names = terms(text)
    targeted = [f"site:{domain} {text[:280]}" for name, domain in named_domains.items()
                if set(name.split()) <= names and not any(f"site:{domain}" in query.casefold() for query in queries)]
    return list(dict.fromkeys([*targeted[:1], *queries]))[:3]


async def run_researcher(state, config):
    context = {**query_context(state), "workflow": workflow(state)}
    plan = await structured(
        gemini, SearchPlan,
        """Plan up to three distinct, concise web searches for this inquiry. Prioritize primary
        documents and authoritative evidence. Use site: filters for known primary publishers.
        For product measurements target manufacturer
        specifications and an identified model. For empirical topics seek official data or
        primary research. For debates cover material evidence on both sides. Do not manufacture
        a competing perspective for a factual question. Return search queries only.""",
        context,
    )
    sources = merge_sources(await search_evidence(prioritize_primary_queries(state, plan.queries), limit=3))
    emit("activity", phase="retrieved", message=f"Retrieved {len(sources)} distinct sources", source_count=len(sources))
    evidence, = await retrieve(thread_key(config), sources, [state["topic"]], limit=8)
    if evidence:
        summary = await structured(
            gemini, ResearchSynthesis,
            """Summarize the relevant retrieved evidence. Identify credible primary evidence,
            distinguish secondary reporting, and accurately link only source URLs in the evidence.
            A report quoting an institution is still secondary reporting. For factual queries
            investigate the answer and its qualifications without inventing a controversy.
            Call out gaps and uncertainties. Keep the summary concise.""",
            {**context, "evidence": evidence},
        )
        findings = summary.findings
    else:
        findings = "The searches returned no usable source excerpts."
    return {"research_findings": findings, "research_sources": sources, "status": "in_progress"}
