from statistics import mean

from debagents.evidence import audit_evidence
from debagents.models import groq
from debagents.runtime import structured
from debagents.schemas import DebateEvaluation
from debagents.workflows import query_context, workflow

SCORE_FIELDS = ("relevance", "logical_consistency", "evidence_quality", "balance",
                "counterargument_quality", "verdict_quality")
RUBRIC = """Evaluate the supplied part of an evidence-driven inquiry on the specified 1–10 scales.
Judge relevance, reasoning, source selection, and the evidence actually shown. Missing context
may be outside this batch or compacted. Do not penalize omissions from the evaluator payload.
For debates, give credit for appropriate concessions and challenge only genuine disagreements.
Do not reward symmetrical opposition to established facts. For factual questions set balance
and counterargument quality to null. Verdict quality means conclusion quality for factual
questions. Citation integrity and quote grounding alone cannot establish factual accuracy.
Claim counts are audited independently, so omit both estimated claim counts. Return concise
findings and recommendations specific to this batch."""


def calculate_metrics(state):
    reports = state.get("fact_checks", [])
    verifications = [item for report in reports for item in report.verifications]
    classifications = dict.fromkeys(("supported", "contradicted", "partially_supported", "insufficient_evidence"), 0)
    grounded = 0
    for item in verifications:
        classifications[item.verdict] += 1
        grounded += bool(item.evidence_references)
    total = len(verifications)
    extracted_ids = {claim.id for claim in state.get("claims", []) if claim.kind == "factual"}
    assessed_ids = extracted_ids & {item.claim_id for item in verifications}
    registered = "claims" in state
    return {
        **audit_evidence(state),
        "completed_rounds": state.get("current_round", 0),
        "total_arguments": len(state.get("arguments", [])),
        "evaluated_claim_instances": total,
        "claim_classifications": classifications,
        "quotation_grounded_rate": grounded / total if total else None,
        "grounded_claim_instances": grounded,
        "insufficient_evidence_rate": classifications["insufficient_evidence"] / total if total else None,
        "extracted_factual_claims": len(extracted_ids) if registered else None,
        "assessed_factual_claims": len(assessed_ids) if registered else None,
        "factual_claim_coverage": len(assessed_ids) / len(extracted_ids) if extracted_ids else None,
    }


async def evaluate_debate(state):
    if state.get("status") != "completed":
        raise ValueError("Only completed inquiries can be evaluated.")
    metrics = calculate_metrics(state)
    route = workflow(state)
    rounds = sorted({item.round_number for item in state.get("arguments", [])}
                    | {report.round_number for report in state.get("fact_checks", [])})
    batches = [rounds[index:index + 2] for index in range(0, len(rounds), 2)] or [[]]
    reviews = []
    for index, batch in enumerate(batches):
        arguments = [item.model_dump() for item in state.get("arguments", []) if item.round_number in batch]
        checked = [item.model_dump(exclude={"search_query"}) for report in state.get("fact_checks", [])
                   if report.round_number in batch for item in report.verifications]
        conclusion = state.get("answer") or state.get("verdict")
        review = await structured(
            groq, DebateEvaluation, RUBRIC,
            {**query_context(state), "workflow": route, "rounds_in_this_batch": batch,
             "batch": index + 1, "batch_count": len(batches), "arguments": arguments, "claim_checks": checked,
             "conclusion": conclusion.model_dump() if conclusion else None},
        )
        reviews.append(review)
    scores = {}
    for field in SCORE_FIELDS:
        values = [getattr(review, field) for review in reviews if getattr(review, field) is not None]
        applicable = route != "factual" or field not in {"balance", "counterargument_quality"}
        scores[field] = round(mean(values), 2) if values and applicable else None
    notes = {field: list(dict.fromkeys(item for review in reviews for item in getattr(review, field)))
             for field in ("strengths", "weaknesses", "recommendations")}
    visible_scores = [value for value in scores.values() if value is not None]
    return {
        "overall_score": round(mean(visible_scores), 2) if visible_scores else None,
        "deterministic_metrics": metrics,
        "estimated_claim_coverage": None,
        "evaluation_batch_count": len(batches),
        "evaluation": {
            **scores, **notes,
            "estimated_factual_claims": None, "estimated_covered_claims": None,
            "summary": "\n\n".join(review.summary for review in reviews),
        },
    }
