import asyncio
from contextlib import asynccontextmanager

import pytest
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

from debagents import agents, claims, evaluator, fact_checker, researcher, workflows
import debagents.graph as graph_module
from debagents.evidence import audit_evidence
from debagents.graph import build_graph
from debagents.runtime import ExecutionError, fit_payload, estimate_tokens, encode, retry_provider, error_status
from debagents.schemas import (
    ClaimExtraction, ClaimVerification, DebateArgument, DebateEvaluation, DebateVerdict, EvidenceReference,
    ExtractedClaim, FactCheckReport, FactualAnswer, FactualDraft, ModeratorDecision, QueryClassification, VerificationBatch,
)
from debagents.service import DebateService
from debagents.sessions import make_config, get_interrupt
from debagents.state import create_initial_state
from debagents.storage import create_serializer, open_checkpointer

URL = "https://airbus.com/technical"
QUOTE = "The Airbus A320 measures 37.57 metres long."


@pytest.fixture
def model_stubs(monkeypatch):
    async def fake(model, schema, prompt, payload, **options):
        if schema is QueryClassification:
            question = payload["query"]
            if "richest" in question and "GDP" not in payload["context"]:
                return schema(kind="clarification", question="GDP total or per capita?", reasoning="Both are possible.")
            route = "debate" if question.startswith("Should") else "factual"
            return schema(kind=route, reasoning="Classified by fixture")
        if schema is researcher.SearchPlan:
            return schema(queries=["Airbus A320 specifications"])
        if schema is researcher.ResearchSynthesis:
            return schema(findings=QUOTE)
        if schema is FactualDraft:
            return schema(findings=[QUOTE])
        if schema is ClaimExtraction:
            return schema(claims=[ExtractedClaim(text=QUOTE, kind="factual"),
                                  ExtractedClaim(text="Use rail instead", kind="recommendation")])
        if schema is VerificationBatch:
            return schema(verifications=[
                ClaimVerification(claim_id=item["claim_id"], claim=item["claim"], speaker=item["speaker"],
                                  verdict="supported", reasoning="The specification gives the measurement.",
                                  evidence_references=[EvidenceReference(source_url=URL, quote=QUOTE)])
                for item in payload["claims"]
            ])
        if schema is FactualAnswer:
            return schema(summary=QUOTE, claim_ids=[payload["verified_claims"][0]["claim_id"]])
        if schema is DebateArgument:
            return schema(speaker="Fixture", position="neutral", claim="Proposal for round " + str(payload["round"]),
                          reasoning="Argument", confidence=.5, round_number=1, evidence=[URL])
        if schema is ModeratorDecision:
            return schema(decision="continue", reasoning="More to discuss.")
        if schema is DebateVerdict:
            return schema(outcome="conditional", summary="Conclusion", confidence=.6)
        if schema is DebateEvaluation:
            return schema(relevance=8, logical_consistency=8, evidence_quality=7, balance=8,
                          counterargument_quality=8, verdict_quality=8, summary="Evaluation")
        pytest.fail("Unexpected schema " + schema.__name__)

    async def search(*args, **kwargs):
        return [{"url": URL, "title": "A320 specification", "content": QUOTE}]

    for module in (agents, claims, evaluator, fact_checker, researcher, workflows):
        monkeypatch.setattr(module, "structured", fake)
    monkeypatch.setattr(researcher, "search_evidence", search)
    monkeypatch.setenv("DEBAGENTS_RAG", "off")


def memory_graph():
    return build_graph(InMemorySaver(serde=create_serializer()))


def test_factual_workflow_and_deterministic_evaluation(model_stubs):
    async def run():
        graph = memory_graph()
        config = make_config("factual-test")
        state = await graph.ainvoke(create_initial_state("Is an average car smaller than an average Airbus plane?"), config)
        assert state["classification"].kind == "factual"
        assert state["answer"].claim_ids
        assert not state["arguments"] and not state["verdict"]
        assert [item["node"] for item in state["telemetry"]] == ["classifier", "researcher", "factual_draft", "fact_checker", "answer"]
        evaluated = await evaluator.evaluate_debate(state)
        metrics = evaluated["deterministic_metrics"]
        assert metrics["extracted_factual_claims"] == metrics["assessed_factual_claims"] == 1
        assert metrics["factual_claim_coverage"] == 1
        assert evaluated["evaluation"]["balance"] is None
        assert metrics["citation_validity_rate"] is None
    asyncio.run(run())


def test_clarification_is_restored_from_sqlite_and_reroutes(model_stubs, tmp_path):
    async def run():
        db = tmp_path / "clarification.sqlite3"
        config = make_config("clarify")
        async with open_checkpointer(db) as saver:
            graph = build_graph(saver)
            await graph.ainvoke(create_initial_state("Which country is the richest?", human_intervention_enabled=False), config)
        async with open_checkpointer(db) as saver:
            graph = build_graph(saver)
            snapshot = await graph.aget_state(config)
            assert get_interrupt(snapshot)["kind"] == "clarification"
            assert snapshot.values["classification"].kind == "clarification"
            resumed = await graph.ainvoke(Command(resume={"action": "clarify", "feedback": "Nominal GDP"}), config)
            assert resumed["status"] == "completed" and resumed["classification"].kind == "factual"
            assert resumed["answer"].summary
    asyncio.run(run())


@pytest.mark.parametrize("finish", [False, True])
def test_interactive_debate_continues_or_finishes_early(model_stubs, finish):
    async def run():
        graph = memory_graph()
        config = make_config("debate-test")
        max_rounds = 3 if finish else 2
        await graph.ainvoke(create_initial_state("Should governments expand nuclear energy?", max_rounds=max_rounds), config)
        assert get_interrupt(await graph.aget_state(config))["round"] == 1
        action = "finish" if finish else "continue"
        state = await graph.ainvoke(Command(resume={"action": action}), config)
        assert state["current_round"] == (1 if finish else 2)
        assert len(state["arguments"]) == state["current_round"] * 2
        assert state["verdict"].outcome == "conditional"
        assert len([item for item in state["claims"] if item.kind == "factual"]) == 1
        assert evaluator.calculate_metrics(state)["factual_claim_coverage"] == 1
    asyncio.run(run())


def test_semantic_dedup_guard_respects_material_changes():
    extracted = ExtractedClaim(text="Airbus A320 aircraft length is exactly 37.57 metres", kind="factual")
    original, _ = claims.register_claims([], [("Researcher", extracted)], 1)
    same = extracted.model_copy(update={"text": "The Airbus A320 aircraft length equals exactly 37.57 metres", "equivalent_to": original[0].id})
    different = same.model_copy(update={"text": "The Airbus A320 aircraft length equals exactly 38.57 metres"})
    catalog, active = claims.register_claims(original, [("Opponent", same), ("Opponent", different)], 2)
    assert len(catalog) == len(active) == 2
    assert {appear.round_number for appear in catalog[0].appearances} == {1, 2}


def test_citations_and_legacy_evaluation_counts():
    argument = DebateArgument(speaker="Proponent", position="support", claim="Example", reasoning="Example",
                              round_number=1, confidence=.5, evidence=[URL + "?utm_source=x", "No link", "https://unknown.test/a"])
    state = {"arguments": [argument], "research_sources": [{"url": URL, "content": QUOTE}]}
    result = audit_evidence(state)
    assert result["citation_validity_rate"] == .5
    assert result["citation_completeness_rate"] == 1 / 3
    assert result["missing_citation_count"] == 1
    assert evaluator.calculate_metrics(state)["extracted_factual_claims"] is None
    with pytest.raises(ValueError, match="covered cannot exceed"):
        DebateEvaluation(relevance=8, logical_consistency=8, evidence_quality=7, verdict_quality=7,
                         summary="", estimated_factual_claims=7, estimated_covered_claims=8)


def test_answer_does_not_present_secondary_reporting_as_official():
    citation = ClaimVerification(speaker="Researcher", claim="A320 length is 37.57 metres", claim_id="stable",
                                 verdict="supported", reasoning="Secondary report",
                                 evidence_references=[EvidenceReference(source_url="https://reuters.com/article", quote=QUOTE)])
    draft = FactualAnswer(summary="The length comes from verified official specifications.", claim_ids=["stable"])
    answer = workflows.ground_answer(draft, [citation])
    assert "official specifications" not in answer.summary
    assert answer.claim_ids == ["stable"]
    assert "secondary reporting" in answer.limitations[0]


def test_budget_reduction_and_provider_backoff(monkeypatch):
    payload = {"history": ["past " * 340, "later " * 340], "query": "short"}
    assert estimate_tokens(encode(fit_payload(payload, 180))) <= 180
    assert payload["history"][0].startswith("past ")

    class HttpFailure(Exception):
        def __init__(self, status):
            self.status_code = status

    try:
        try:
            raise HttpFailure(503)
        except HttpFailure as error:
            raise ValueError("wrapper") from error
    except ValueError as error:
        assert error_status(error) == 503

    calls, sizes, sleeps = [], [100], []

    async def sleep(delay):
        sleeps.append(delay)

    async def invoke():
        calls.append(sizes[-1])
        if len(calls) < 3:
            raise HttpFailure(413 if len(calls) == 1 else 503)
        return "ok"

    def reduce():
        sizes.append(50)
        return True

    monkeypatch.setattr("debagents.runtime.asyncio.sleep", sleep)
    assert asyncio.run(retry_provider(invoke, reduce)) == "ok"
    assert calls == [100, 50, 50] and len(sleeps) == 1


def test_stream_events_and_heartbeat(model_stubs):
    async def run():
        service = DebateService(memory_graph(), None, heartbeat=.0005)
        identifier = "stream-test"
        service.active_sessions.add(identifier)
        chunks = [part async for part in service.stream_debate(identifier, create_initial_state("Which country is the richest?"))]
        stream = "".join(chunks)
        assert ": heartbeat" in stream
        assert "event: node_started" in stream and "event: node_update" in stream
        assert "event: awaiting_input" in stream
        assert not service.active_sessions
    asyncio.run(run())


def test_failed_execution_recovers_without_restarting_completed_nodes(model_stubs, monkeypatch):
    original = graph_module.run_proponent
    calls = 0

    async def temporary_failure(state, config):
        nonlocal calls
        calls += 1
        if calls == 1:
            raise ExecutionError("Provider temporarily unavailable.")
        return await original(state, config)

    monkeypatch.setattr(graph_module, "run_proponent", temporary_failure)

    async def run():
        service = DebateService(memory_graph(), None)
        identifier = "failure-test"
        initial = create_initial_state("Should governments expand nuclear energy?", max_rounds=1)
        service.active_sessions.add(identifier)
        failed = "".join([part async for part in service.stream_debate(identifier, initial)])
        assert "event: error" in failed and "Provider temporarily unavailable" in failed
        assert (await service.get_debate(identifier))["status"] == "in_progress"
        assert not service.active_sessions
        service.active_sessions.add(identifier)
        recovered = "".join([part async for part in service.stream_debate(identifier, None)])
        assert "event: finished" in recovered and "event: error" not in recovered
        saved = await service.get_debate(identifier)
        assert saved["status"] == "completed" and len(saved["state"]["arguments"]) == 2
        assert sum(item["node"] == "researcher" for item in saved["state"]["telemetry"]) == 1

    asyncio.run(run())
