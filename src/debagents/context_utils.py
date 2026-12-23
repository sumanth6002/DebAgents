def compact_sources(
    sources: list[dict],
    max_sources: int = 8,
    max_content_chars: int = 450
) -> list[dict]:

    return [
        {
            "title": str(source.get("title") or "")[:160],
            "url": source.get("url", ""),
            "content": str(
                source.get("content") or ""
            )[:max_content_chars]
        }
        for source in sources[-max_sources:]
    ]


def compact_arguments(
    arguments,
    max_arguments: int = 4,
    max_reasoning_chars: int = 800
) -> list[dict]:

    return [
        {
            "speaker": argument.speaker,
            "round_number": argument.round_number,
            "claim": argument.claim[:500],
            "reasoning": argument.reasoning[
                :max_reasoning_chars
            ],
            "evidence": argument.evidence[:3]
        }
        for argument in arguments[-max_arguments:]
    ]


def compact_fact_checks(reports) -> list[dict]:

    return [
        {
            "round": report.round_number,
            "verifications": [
                {
                    "claim": verification.claim[:350],
                    "verdict": verification.verdict,
                    "reasoning": verification.reasoning[:250]
                }
                for verification in report.verifications[:6]
            ]
        }
        for report in reports[-2:]
    ]