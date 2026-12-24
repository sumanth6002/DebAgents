from langchain_core.messages import AIMessage

from debagents.evidence import citation_issues, normalize_text
from debagents.models import gemini, groq
from debagents.prompts import JUDGE_PROMPT, MODERATOR_PROMPT, OPPONENT_PROMPT, PROPONENT_PROMPT
from debagents.retrieval import retrieve, terms, thread_key
from debagents.runtime import structured
from debagents.schemas import DebateArgument, DebateVerdict, ModeratorDecision
from debagents.workflows import query_context


def argument_history(state, query, limit=8):
    relevant = terms(query)
    arguments = state["arguments"]
    ranked = sorted(reversed(arguments), key=lambda item: (
        item.round_number >= state["current_round"], len(terms(item.claim) & relevant)
    ), reverse=True)
    return [{"round": item.round_number, "speaker": item.speaker, "claim": item.claim,
             "reasoning": item.reasoning, "evidence": item.evidence,
             "concessions": getattr(item, "concessions", [])} for item in ranked[:limit]]


def verification_history(state):
    reports = state.get("fact_checks", [])
    checks = {}
    for report in reversed(reports):
        for item in report.verifications:
            checks.setdefault(item.claim_id or normalize_text(item.claim), {
                "claim_id": item.claim_id, "claim": item.claim, "verdict": item.verdict,
                "sources": item.source_urls, "reasoning": item.reasoning,
            })
    return list(checks.values())


async def run_participant(state, config, model, prompt, speaker, position):
    previous = state["arguments"]
    decision = state["moderator_decision"]
    focus = decision.next_round_focus if decision else ""
    opposing = next((item.claim for item in reversed(previous) if item.speaker != speaker), "")
    query = " ".join(filter(None, [state["topic"], focus, opposing]))
    evidence, = await retrieve(thread_key(config), state["research_sources"], [query], limit=6)
    payload = {
        **query_context(state), "round": state["current_round"] + 1, "research": state["research_findings"],
        "evidence": evidence, "previous_arguments": argument_history(state, query),
        "fact_checks": verification_history(state), "moderator_focus": focus,
        "human_feedback": state["moderator_feedback"],
    }
    prompt += """ Cite exact retrieved source URLs within evidence entries. Use evidence only for
    claims it substantiates and acknowledge absent evidence. Before adding a new argument,
    concede established facts and explicitly acknowledge strong opposing evidence. Do not
    repeat a prior claim as new. If the record leaves no credible opposition, say so plainly
    and discuss only material limitations. The Opponent may use a neutral position when
    there is no substantive case against the proposition."""
    response = await structured(model, DebateArgument, prompt, payload)
    if any(normalize_text(item.claim) == normalize_text(response.claim) for item in previous if item.speaker == speaker):
        payload["repeated_claim"] = response.claim
        response = await structured(model, DebateArgument, prompt + " The repeated claim already appears in your earlier rounds. Address a new substantive point or explicitly concede that nothing material remains.", payload)
    response.round_number = state["current_round"] + 1
    response.speaker = speaker
    if response.position != "neutral" or position != "oppose":
        response.position = position
    response.citation_issues = citation_issues(response, state["research_sources"])
    return {"arguments": [response], "messages": [AIMessage(content=response.claim, name=speaker.lower())]}


async def run_proponent(state, config):
    return await run_participant(state, config, gemini, PROPONENT_PROMPT, "Proponent", "support")


async def run_opponent(state, config):
    return await run_participant(state, config, groq, OPPONENT_PROMPT, "Opponent", "oppose")


async def run_moderator(state, config):
    response = await structured(
        gemini, ModeratorDecision, MODERATOR_PROMPT + " Recommend finishing once no substantive uncertainty or disagreement can usefully be addressed.",
        {**query_context(state), "completed_rounds": state["current_round"], "max_rounds": state["max_rounds"],
         "arguments": argument_history(state, state["topic"]), "fact_checks": verification_history(state)},
    )
    return {"moderator_decision": response}


async def run_judge(state, config):
    response = await structured(
        gemini, DebateVerdict,
        JUDGE_PROMPT + """ Only claims classified as supported with grounded evidence may be treated
        as established in this debate. Label partially supported claims as tentative and leave
        unresolved, contradicted or unverified claims out of your factual premises. Concessions
        of established facts are good reasoning. Model confidence is a qualitative self-assessment.""",
        {**query_context(state), "arguments": argument_history(state, state["topic"], limit=14),
         "fact_checks": verification_history(state),
         "moderator_review": state["moderator_decision"].model_dump() if state["moderator_decision"] else None},
    )
    return {"verdict": response, "status": "completed"}
