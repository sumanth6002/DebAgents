import re
from hashlib import sha256

from debagents.evidence import normalize_text
from debagents.models import gemini
from debagents.retrieval import terms
from debagents.runtime import structured
from debagents.schemas import AtomicClaim, ClaimAppearance, ClaimExtraction

QUALIFIERS = set("not no never may might can could will must always sometimes all only few most some more less least greater fewer average median minimum maximum before after annual monthly nominal real per higher lower larger smaller increase decrease rising falling".split())


def identity(text):
    return normalize_text(text).strip(" .,;:!?")


def material_terms(text):
    words = set(re.findall(r"[^\W_]+", text.casefold()))
    numbers = tuple(re.findall(r"\d+(?:[.,]\d+)*", text))
    return numbers, words & QUALIFIERS


def equivalent(candidate, previous):
    if material_terms(candidate) != material_terms(previous):
        return False
    first, second = terms(candidate), terms(previous)
    return bool(first and second and len(first & second) / len(first | second) >= .6)


def register_claims(previous, extracted, round_number):
    claims = {claim.id: claim for claim in previous}
    active = {}
    for speaker, item in extracted:
        text = item.text.strip()
        if not text:
            continue
        key = sha256(f"{item.kind}\n{identity(text)}".encode()).hexdigest()[:20]
        candidate = claims.get(item.equivalent_to)
        if candidate and candidate.kind == item.kind and equivalent(text, candidate.text):
            key = candidate.id
        appearance = ClaimAppearance(speaker=speaker, round_number=round_number)
        claim = claims.get(key) or AtomicClaim(id=key, text=text, kind=item.kind, appearances=[])
        if appearance not in claim.appearances:
            claim = claim.model_copy(update={"appearances": [*claim.appearances, appearance]})
        claims[key] = claim
        if claim.kind == "factual":
            active[key] = claim
    return list(claims.values()), list(active.values())


async def extract_claims(state, round_number):
    previous = state.get("claims", [])
    draft = state.get("factual_draft")
    if draft:
        statements = {"Answer researcher": draft.findings}
    else:
        statements = {argument.speaker: [argument.claim, argument.reasoning, *argument.evidence]
                      for argument in state.get("arguments", []) if argument.round_number == round_number}
    if not any(statements.values()):
        return previous, []
    catalog = previous
    active = {}
    for speaker, text in statements.items():
        query_terms = terms(" ".join(text))
        candidates = sorted(catalog, key=lambda item: len(terms(item.text) & query_terms), reverse=True)[:18]
        result = await structured(
            gemini, ClaimExtraction,
            """Extract the important distinct atomic assertions from all supplied statements,
            including claims hidden in reasoning and evidence text. Split conjunctions when
            they make separately verifiable assertions. Preserve numbers, dates, entities,
            direction and qualifiers. Mark opinions, recommendations and predictions as
            such instead of treating them as empirical facts. Use equivalent_to only for
            prior IDs making exactly the same assertion, including qualifiers and scope.
            Omit rhetorical questions, duplicates within this batch, links alone and
            details that were not asserted. Give factual assertions priority.""",
            {"statements": text, "prior_claims": [{"id": item.id, "text": item.text} for item in candidates]},
        )
        catalog, current = register_claims(catalog, [(speaker, item) for item in result.claims], round_number)
        active.update((claim.id, claim) for claim in current)
    return catalog, list(active.values())
