from pydantic import BaseModel, Field, model_validator
from typing import Literal


class QueryClassification(BaseModel):
    kind: Literal["factual", "debate", "clarification"]
    reasoning: str
    question: str = ""
    missing_criteria: list[str] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def require_question(self):
        if self.kind == "clarification" and not self.question.strip():
            raise ValueError("Clarification requires a question.")
        return self


class CitationIssue(BaseModel):
    kind: Literal["unknown", "missing"]
    evidence: str
    url: str | None = None


class DebateArgument(BaseModel):

    speaker: str
    position: Literal["support", "oppose", "neutral"]
    claim: str
    reasoning: str

    evidence: list[str] = Field(
        default_factory=list
    )

    round_number: int = Field(ge=1)
    confidence: float = Field(ge=0, le=1)
    citation_issues: list[CitationIssue] = Field(default_factory=list)
    concessions: list[str] = Field(default_factory=list)


ClaimKind = Literal["factual", "opinion", "recommendation", "prediction"]


class ExtractedClaim(BaseModel):
    text: str
    kind: ClaimKind
    equivalent_to: str | None = None


class ClaimExtraction(BaseModel):
    claims: list[ExtractedClaim] = Field(max_length=18)


class ClaimAppearance(BaseModel):
    speaker: str
    round_number: int


class AtomicClaim(BaseModel):
    id: str
    text: str
    kind: ClaimKind
    appearances: list[ClaimAppearance]


class FactualDraft(BaseModel):
    findings: list[str] = Field(default_factory=list, max_length=12)


class FactualAnswer(BaseModel):
    summary: str
    claim_ids: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)


class DebateVerdict(BaseModel):

    outcome: Literal[
        "supports",
        "opposes",
        "conditional",
        "inconclusive"
    ]

    summary: str

    strongest_arguments: list[str] = Field(
        default_factory=list
    )

    unresolved_questions: list[str] = Field(
        default_factory=list
    )

    confidence: float = Field(ge=0, le=1)


class ModeratorDecision(BaseModel):

    decision: Literal["continue", "finish"]
    reasoning: str

    unresolved_issues: list[str] = Field(
        default_factory=list
    )

    next_round_focus: str = ""


class EvidenceReference(BaseModel):

    source_url: str

    quote: str = Field(
        description=(
            "Exact verbatim excerpt from the retrieved "
            "source that supports or contradicts the claim."
        )
    )


class ClaimVerification(BaseModel):

    speaker: str
    claim: str

    verdict: Literal[
        "supported",
        "contradicted",
        "partially_supported",
        "insufficient_evidence"
    ]

    reasoning: str
    claim_id: str | None = None
    rejected_source_urls: list[str] = Field(default_factory=list)

    source_urls: list[str] = Field(
        default_factory=list
    )

    evidence_references: list[EvidenceReference] = Field(
        default_factory=list
    )

    search_query: str | None = Field(
        default=None,
        description=(
            "A neutral search query to investigate the claim "
            "when existing evidence is insufficient."
        )
    )


class FactCheckReport(BaseModel):

    round_number: int = Field(ge=1)

    verifications: list[ClaimVerification] = Field(
        default_factory=list
    )

    summary: str
    downgraded_count: int | None = None


class VerificationBatch(BaseModel):
    verifications: list[ClaimVerification]


class DebateEvaluation(BaseModel):

    relevance: int = Field(ge=1, le=10)

    logical_consistency: int = Field(ge=1, le=10)

    evidence_quality: int = Field(ge=1, le=10)

    balance: int | None = Field(default=None, ge=1, le=10)

    counterargument_quality: int | None = Field(default=None, ge=1, le=10)

    verdict_quality: int = Field(ge=1, le=10)

    estimated_factual_claims: int | None = Field(default=None, ge=0)

    estimated_covered_claims: int | None = Field(default=None, ge=0)

    strengths: list[str] = Field(
        default_factory=list
    )

    weaknesses: list[str] = Field(
        default_factory=list
    )

    recommendations: list[str] = Field(
        default_factory=list
    )

    summary: str

    @model_validator(mode="after")
    def validate_estimate(self):
        total, covered = self.estimated_factual_claims, self.estimated_covered_claims
        if (total is None) != (covered is None) or (total is not None and covered > total):
            raise ValueError("Claim estimates require both counts and covered cannot exceed total.")
        return self
