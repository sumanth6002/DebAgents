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

    @model_validator(mode="after")
    def trim_topic(self):
        self.topic = self.topic.strip()
        if len(self.topic) < 3:
            raise ValueError("Enter a question or proposition with at least three characters.")
        return self


class ResumeDebateRequest(BaseModel):

    action: Literal[
        "continue",
        "redirect",
        "finish",
        "clarify"
    ]

    feedback: str = Field(
        default="",
        max_length=2000
    )

    @model_validator(mode="after")
    def validate_feedback(self):

        if (
            self.action in ("redirect", "clarify")
            and not self.feedback.strip()
        ):
            raise ValueError(
                f"{self.action.capitalize()} requires feedback."
            )

        return self
