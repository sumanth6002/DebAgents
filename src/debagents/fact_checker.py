import logging
from itertools import batched

from debagents.claims import extract_claims
from debagents.evidence import canonical_url, exact_quote, merge_sources, retrieved_texts
from debagents.models import gemini
from debagents.retrieval import retrieve, terms, thread_key
from debagents.runtime import ExecutionError, emit, structured
from debagents.schemas import ClaimVerification, EvidenceReference, FactCheckReport, VerificationBatch
from debagents.targeted_research import search_missing_evidence

logger = logging.getLogger(__name__)


def validate_report(report, sources):
    source_index = {canonical_url(source["url"]): source for source in sources}
    downgraded = 0
    for item in report.verifications:
        references = []
        rejected = list(item.rejected_source_urls)
        for reference in item.evidence_references:
            source = source_index.get(canonical_url(reference.source_url))
            if not source:
                rejected.append(reference.source_url)
                continue
            for retrieved in retrieved_texts(source):
                quote = exact_quote(reference.quote, retrieved)
                if quote and terms(item.claim) & terms(quote + " " + str(source.get("title") or "")):
                    grounded = EvidenceReference(source_url=source["url"], quote=quote)
                    if grounded not in references:
                        references.append(grounded)
                    break
            else:
                rejected.append(reference.source_url)
        accepted = {canonical_url(ref.source_url) for ref in references}
        rejected.extend(url for url in item.source_urls if canonical_url(url) not in accepted)
        item.evidence_references = references
        item.source_urls = list(dict.fromkeys(ref.source_url for ref in references))
        item.rejected_source_urls = list(dict.fromkeys(rejected))
        if item.verdict != "insufficient_evidence" and not references:
            item.verdict = "insufficient_evidence"
            item.reasoning = "The proposed quotations could not be grounded in relevant retrieved source text."
            downgraded += 1
    report.downgraded_count = downgraded
    return report


def unresolved(claim, speaker):
    return ClaimVerification(claim_id=claim.id, claim=claim.text, speaker=speaker,
                             verdict="insufficient_evidence", reasoning="No sufficient verification was returned.",
                             search_query=claim.text)


async def verify_claims(claims, sources, thread_id, round_number):
    checks = []
    downgraded = 0
    for batch in batched(claims, 3):
        evidence = await retrieve(thread_id, sources, [claim.text for claim in batch], limit=4)
        items = [{"claim_id": claim.id, "claim": claim.text, "speaker": claim.appearances[-1].speaker} for claim in batch]
        result = await structured(
            gemini, VerificationBatch,
            """Verify each supplied claim ID separately. Compare the exact entity, measure, scope,
            date, units and relationship in the claim against the excerpts retrieved for it.
            Topical similarity alone is insufficient. Describe how the quotation supports or
            refutes that particular assertion. Prefer original official documentation or primary
            research when it directly applies. Treat a secondary source as secondary.
            Use contradicted only when evidence refutes the assertion. Use insufficient_evidence
            when proof or a material qualifier is absent. For a positive, partial or contradictory
            result include a verbatim quote of at least twenty characters and its actual source URL.
            For unresolved or partial claims give a neutral search query targeting the missing evidence.
            Return every claim ID exactly as supplied and at most two quotations per claim.""",
            {"claims": items, "evidence": [{"claim_id": claim.id, "excerpts": excerpts}
                                          for claim, excerpts in zip(batch, evidence, strict=True)]},
            required=("claims",),
        ) if any(evidence) else VerificationBatch(verifications=[])
        returned = {item.claim_id: item for item in result.verifications}
        verified = []
        for claim, item in zip(batch, items, strict=True):
            found = returned.get(claim.id)
            if found:
                found = found.model_copy(update={"claim": claim.text, "speaker": item["speaker"], "rejected_source_urls": []})
            verified.append(found or unresolved(claim, item["speaker"]))
        # Constrain a quotation to the evidence supplied for this specific claim.
        for item, excerpts in zip(verified, evidence, strict=True):
            report = FactCheckReport(round_number=round_number, verifications=[item], summary="")
            urls = {canonical_url(excerpt["url"]) for excerpt in excerpts}
            available = [source for source in sources if canonical_url(source["url"]) in urls]
            supplied = []
            for reference in item.evidence_references:
                if any(canonical_url(reference.source_url) == canonical_url(excerpt["url"])
                       and exact_quote(reference.quote, excerpt["text"]) for excerpt in excerpts):
                    supplied.append(reference)
                else:
                    item.rejected_source_urls.append(reference.source_url)
            item.evidence_references = supplied
            validate_report(report, available)
            downgraded += report.downgraded_count or 0
            checks.append(item)
    return checks, downgraded


async def run_fact_checker(state, config=None):
    thread_id = thread_key(config or {})
    round_number = state["current_round"] + 1
    catalog, claims = await extract_claims(state, round_number)
    sources = merge_sources(state["research_sources"])
    emit("activity", phase="verification", message=f"Verifying {len(claims)} distinct factual claims", claim_count=len(claims))
    previous = {item.claim_id: item for report in state.get("fact_checks", []) for item in report.verifications
                if item.claim_id and item.verdict in ("supported", "contradicted") and item.evidence_references}
    pending = [claim for claim in claims if claim.id not in previous]
    checks, downgraded = await verify_claims(pending, sources, thread_id, round_number)
    by_id = {item.claim_id: item for item in checks}
    followups = [claim for claim in pending if by_id[claim.id].verdict in ("insufficient_evidence", "partially_supported")][:2]
    if followups:
        emit("activity", phase="search", message="Seeking additional evidence for unresolved claims")
        try:
            found = await search_missing_evidence([by_id[claim.id].search_query or claim.text for claim in followups])
        except ExecutionError as error:
            logger.warning("Targeted search unavailable: %s", error)
            emit("activity", phase="search", message="Follow-up search unavailable. Unresolved claims remain flagged.")
            found = []
        expanded = merge_sources(sources, found)
        if expanded != sources:
            sources = expanded
            updated, retry_downgraded = await verify_claims(followups, sources, thread_id, round_number)
            downgraded += retry_downgraded
            for item in updated:
                before = by_id[item.claim_id]
                if item.verdict != "insufficient_evidence" or before.verdict == "insufficient_evidence":
                    item.rejected_source_urls = list(dict.fromkeys([*before.rejected_source_urls, *item.rejected_source_urls]))
                    by_id[item.claim_id] = item
                else:
                    before.rejected_source_urls = list(dict.fromkeys([*before.rejected_source_urls, *item.rejected_source_urls]))
    final = [(by_id.get(claim.id) or previous[claim.id]).model_copy(update={"speaker": claim.appearances[-1].speaker})
             for claim in claims]
    report = FactCheckReport(round_number=round_number, verifications=final, downgraded_count=downgraded,
                             summary=f"{len(final)} distinct factual claims assessed.")
    return {"claims": catalog, "fact_checks": [report], "research_sources": sources}
