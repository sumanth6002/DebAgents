
from debagents.state import create_initial_state
from debagents.schemas import DebateArgument
from debagents.fact_checker import run_fact_checker

state = create_initial_state(
    topic="Is blue the most popular colour?"
)

state["arguments"] = [
    DebateArgument(
        speaker="Proponent",
        position="support",
        claim="90 percent of surveyed people preferred blue.",
        reasoning="The survey demonstrates overwhelming preference.",
        round_number=1,
        confidence=0.9
    )
]

state["research_sources"] = [
    {
        "title": "Synthetic test survey",
        "url": "https://example.com/test-survey",
        "content": (
            "The survey found that between 23 and 33 percent "
            "of respondents preferred blue."
        )
    }
]

result = run_fact_checker(state)

report = result["fact_checks"][0]

print(report.model_dump_json(indent=2))