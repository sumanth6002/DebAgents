from pydantic import BaseModel, Field
from typing import Literal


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


class DebateEvaluation(BaseModel):

    relevance: int = Field(ge=1, le=10)

    logical_consistency: int = Field(ge=1, le=10)

    evidence_quality: int = Field(ge=1, le=10)

    balance: int = Field(ge=1, le=10)

    counterargument_quality: int = Field(ge=1, le=10)

    verdict_quality: int = Field(ge=1, le=10)

    estimated_factual_claims: int = Field(ge=0)

    estimated_covered_claims: int = Field(ge=0)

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