from typing import Literal

from pydantic import BaseModel, Field, model_validator


class CreateDebateRequest(BaseModel):

    topic: str = Field(
        min_length=3,
        max_length=500
    )

    context: str = Field(
        default="",
        max_length=4000
    )

    max_rounds: int = Field(
        default=3,
        ge=1,
        le=10
    )

    human_intervention_enabled: bool = True


class ResumeDebateRequest(BaseModel):

    action: Literal[
        "continue",
        "redirect",
        "finish"
    ]

    feedback: str = Field(
        default="",
        max_length=2000
    )

    @model_validator(mode="after")
    def validate_feedback(self):

        if (
            self.action == "redirect"
            and not self.feedback.strip()
        ):
            raise ValueError(
                "Redirect requires feedback."
            )

        return self