import argparse
import asyncio
import json
from datetime import datetime, timezone
from statistics import mean
from time import perf_counter
from uuid import uuid4

from langgraph.checkpoint.memory import InMemorySaver

from debagents.evaluator import evaluate_debate
from debagents.graph import build_graph
from debagents.models import close_model_clients
from debagents.sessions import get_interrupt, make_config
from debagents.state import create_initial_state
from debagents.storage import EXPORT_DIR, create_serializer
from debagents.workflows import workflow

CASES = {
    "vehicle_comparison": ("Is an average car smaller than an average Airbus plane?", ""),
    "richest_country": ("Which country is the richest?", ""),
    "energy_policy": ("Should governments expand nuclear energy?", "Consider cost, emissions, safety and energy reliability."),
    "education": ("Should AI replace traditional classroom teaching?", "Consider outcomes, accessibility and social development."),
    "technology_regulation": ("Should AI-generated content be regulated?", "Consider misinformation, innovation and freedom of expression."),
}


async def run_case(graph, name, rounds):
    topic, context = CASES[name]
    config = make_config(str(uuid4()))
    initial = create_initial_state(topic, context, rounds, False)
    result = {"case": name, "topic": topic}
    start = perf_counter()
    try:
        async with asyncio.timeout(240):
            state = await graph.ainvoke(initial, config)
        result["execution_seconds"] = round(perf_counter() - start, 2)
        result["workflow"] = workflow(state)
        snapshot = await graph.aget_state(config)
        pending = get_interrupt(snapshot)
        if pending:
            result.update(status="awaiting_input", question=pending.get("question"))
        elif state.get("status") == "completed":
            result["status"] = "completed"
            started_evaluation = perf_counter()
            try:
                async with asyncio.timeout(100):
                    result.update(await evaluate_debate(state))
            except Exception as error:
                result["evaluation_error"] = str(error) or type(error).__name__
            result["evaluation_seconds"] = round(perf_counter() - started_evaluation, 2)
            result["stage_timings"] = state.get("telemetry", [])
        else:
            result["status"] = "incomplete"
    except Exception as error:
        snapshot = await graph.aget_state(config)
        result.update(status="failed", error=str(error) or type(error).__name__,
                      execution_seconds=round(perf_counter() - start, 2))
        result["next_nodes"] = list(snapshot.next)
        if snapshot.values.get("classification"):
            result["workflow"] = workflow(snapshot.values)
    print(json.dumps({key: result.get(key) for key in ("case", "workflow", "status", "execution_seconds",
                                                      "overall_score", "error", "evaluation_error")}), flush=True)
    return result


async def main(names, rounds, parallel):
    graph = build_graph(InMemorySaver(serde=create_serializer()))
    gate = asyncio.Semaphore(parallel)

    async def guarded(name):
        async with gate:
            return await run_case(graph, name, rounds)

    try:
        results = await asyncio.gather(*(guarded(name) for name in names))
    finally:
        await close_model_clients()
    comparable = [item for item in results if item.get("workflow") == "debate" and item.get("overall_score") is not None]
    report = {
        "timestamp": datetime.now(timezone.utc).isoformat(), "max_rounds": rounds, "parallel": parallel,
        "baseline": {"average_score": 7.58, "average_execution_seconds": [93.97, 105.59], "successful_cases_per_run": 2},
        "comparable_debates": len(comparable),
        "average_debate_score": round(mean(item["overall_score"] for item in comparable), 2) if comparable else None,
        "average_debate_seconds": round(mean(item["execution_seconds"] for item in comparable), 2) if comparable else None,
        "results": results,
    }
    EXPORT_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    path = EXPORT_DIR / f"benchmark_adaptive_{stamp}.json"
    path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Report written to {path}", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run a bounded live provider benchmark")
    parser.add_argument("--case", action="append", choices=CASES)
    parser.add_argument("--rounds", type=int, default=2, choices=range(1, 11))
    parser.add_argument("--parallel", type=int, default=1, choices=(1, 2))
    args = parser.parse_args()
    asyncio.run(main(args.case or list(CASES), args.rounds, args.parallel))
