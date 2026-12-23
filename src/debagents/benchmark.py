import asyncio
import json

from time import perf_counter
from uuid import uuid4
from datetime import datetime, timezone

from langgraph.checkpoint.memory import InMemorySaver

from debagents.graph import build_graph
from debagents.state import create_initial_state

from debagents.storage import (
    EXPORT_DIR,
    create_serializer
)

from debagents.sessions import make_config
from debagents.evaluator import evaluate_debate


BENCHMARK_CASES = [

    {
        "name": "energy_policy",

        "topic": (
            "Should governments expand nuclear energy?"
        ),

        "context": (
            "Consider cost, emissions, safety "
            "and energy reliability."
        )
    },

    {
        "name": "education",

        "topic": (
            "Should AI replace traditional "
            "classroom teaching?"
        ),

        "context": (
            "Consider learning outcomes, "
            "accessibility and social development."
        )
    },

    {
        "name": "technology_regulation",

        "topic": (
            "Should AI-generated content be regulated?"
        ),

        "context": (
            "Consider misinformation, innovation "
            "and freedom of expression."
        )
    }
]


async def run_case(graph, case: dict):

    print(f"\nRunning: {case['name']}")

    thread_id = str(uuid4())

    initial_state = create_initial_state(

        topic=case["topic"],

        context=case["context"],

        max_rounds=2,

        human_intervention_enabled=False
    )

    config = make_config(thread_id)

    start = perf_counter()

    state = await graph.ainvoke(
        initial_state,
        config=config
    )

    debate_seconds = round(
        perf_counter() - start,
        2
    )

    start = perf_counter()

    evaluation = await evaluate_debate(state)

    evaluation_seconds = round(
        perf_counter() - start,
        2
    )

    result = {
        "case": case["name"],

        "topic": case["topic"],

        "debate_seconds": debate_seconds,

        "evaluation_seconds": evaluation_seconds,

        **evaluation
    }

    print(
        "Overall score:",
        result["overall_score"]
    )

    print(
        "Debate execution time:",
        debate_seconds,
        "seconds"
    )

    print(
        "Metrics:",
        result["deterministic_metrics"]
    )

    return result


async def main():

    checkpointer = InMemorySaver(
        serde=create_serializer()
    )

    graph = build_graph(checkpointer)

    results = []

    for case in BENCHMARK_CASES:

        try:

            result = await run_case(
                graph,
                case
            )

            results.append(result)

        except Exception as error:

            print(
                f"Benchmark failed: {error}"
            )

            results.append({
                "case": case["name"],
                "error": str(error)
            })

    successful = [
        result
        for result in results
        if "overall_score" in result
    ]

    average_score = (
        round(
            sum(
                result["overall_score"]
                for result in successful
            ) / len(successful),
            2
        )
        if successful else None
    )

    average_duration = (
        round(
            sum(
                result["debate_seconds"]
                for result in successful
            ) / len(successful),
            2
        )
        if successful else None
    )

    report = {
        "timestamp": datetime.now(
            timezone.utc
        ).isoformat(),

        "total_cases": len(BENCHMARK_CASES),

        "successful_cases": len(successful),

        "average_score": average_score,

        "average_debate_seconds": average_duration,

        "results": results
    }

    EXPORT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    timestamp = datetime.now(
        timezone.utc
    ).strftime("%Y%m%d_%H%M%S")

    output_path = (
        EXPORT_DIR /
        f"benchmark_{timestamp}.json"
    )

    output_path.write_text(
        json.dumps(
            report,
            indent=2,
            ensure_ascii=False
        ),
        encoding="utf-8"
    )

    print("\n===== BENCHMARK COMPLETE =====")

    print(
        "Successful cases:",
        len(successful),
        "/",
        len(BENCHMARK_CASES)
    )

    print("Average score:", average_score)

    print(
        "Average execution time:",
        average_duration,
        "seconds"
    )

    print("Report:", output_path)


if __name__ == "__main__":

    asyncio.run(main())