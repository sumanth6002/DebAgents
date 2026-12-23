
from pydantic import BaseModel, Field
from typing import Literal


class DebateArgument(BaseModel):
    """Represents an argument presented by a debate participant."""

    speaker: str
    position: Literal["support", "oppose", "neutral"]
    claim: str
    reasoning: str
    evidence: list[str] = Field(default_factory=list)
    round_number: int = Field(ge=1)
    confidence: float = Field(ge=0, le=1)


class DebateVerdict(BaseModel):
    """Represents the final assessment of a debate."""

    outcome: Literal[
        "supports",
        "opposes",
        "conditional",
        "inconclusive"
    ]

    summary: str
    strongest_arguments: list[str] = Field(default_factory=list)
    unresolved_questions: list[str] = Field(default_factory=list)
    confidence: float = Field(ge=0, le=1)

class ModeratorDecision(BaseModel):
    decision: Literal["continue", "finish"]
    reasoning: str
    unresolved_issues: list[str] = Field(default_factory=list)
    next_round_focus: str = ""


class ClaimVerification(BaseModel):
    """Assessment of an individual factual claim."""

    speaker: str
    claim: str

    verdict: Literal[
        "supported",
        "contradicted",
        "partially_supported",
        "insufficient_evidence"
    ]

    reasoning: str
    source_urls: list[str] = Field(default_factory=list)

    search_query: str | None = Field(
        default=None,
        description=(
            "A neutral search query to investigate the claim "
            "when existing evidence is insufficient."
        )
    )

class FactCheckReport(BaseModel):
    """Verification report for a debate round."""

    round_number: int = Field(ge=1)

    verifications: list[ClaimVerification] = Field(
        default_factory=list
    )

    summary: str