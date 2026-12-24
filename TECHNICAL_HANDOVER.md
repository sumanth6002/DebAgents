# DebAgents technical handover

This handover reflects the completed implementation and previously recorded checks. **Verified** denotes an observed test, build, browser flow, or benchmark. **Implemented** describes code behavior where live verification was narrower. Deployment readiness is conditional on the configuration below.

## 1. Implementation status

| Status | Scope | Main files |
| --- | --- | --- |
| Complete for the requested local workflows | Adaptive routing, factual answers, six-agent debates, saved clarification, debate intervention, recovery, and session export | `src/debagents/graph.py`, `workflows.py`, `human_input.py`, `service.py`, `sessions.py`, `frontend/src/useWorkspace.ts` |
| Implemented with heuristic limits | Persistent semantic retrieval, source ranking, atomic claim extraction and deduplication, grounded quotations, citation issue tracking, and corrected evaluation | `src/debagents/retrieval.py`, `evidence.py`, `claims.py`, `fact_checker.py`, `evaluator.py` |
| Implemented within a private single-instance deployment model | Provider budgets and retries, SSE heartbeats, telemetry, API access and request limits, responsive workspace, and setup docs | `src/debagents/runtime.py`, `models.py`, `access.py`, `api.py`, `frontend/src/components/`, `README.md` |
| Partial or outside the implemented scope | Uniform live validation across the final configuration, exhaustive claim discovery, independent factual accuracy guarantees, and public multi-tenant deployment | Verification and boundaries below |

In this document, bare Python filenames refer to `src/debagents/`.

## 2. Architecture and evidence flow

**Routing.** LangGraph starts with a structured Groq classifier. Factual queries follow `researcher → factual_draft → fact_checker → answer`. The factual draft supplies candidate assertions for verification, and the answer synthesizes the assessed evidence. Debatable propositions follow Researcher, Proponent, Opponent, Fact-checker, round increment, Moderator, and Judge. Moderation can loop to the Proponent or suspend for continue, redirect, or finish. Ambiguous questions interrupt for criteria, then reroute with clarification appended to the context. The Opponent can concede and take a neutral position when no substantive disagreement remains.

**Retrieval.** The Researcher plans up to three searches and runs them through the Tavily MCP stdio server. Named authorities can receive a domain-targeted query. Original retrieved excerpts and URLs are checkpointed. `retrieval.py` indexes 120-word windows at a 95-word stride in persistent ChromaDB using the local ONNX `all-MiniLM-L6-v2` encoder. Stable IDs derived from session, canonical URL, and content let the index skip existing windows. Queries filter by session metadata and rank cosine similarity alongside lexical overlap and domain-category weights. Initial and follow-up evidence enter the index through retrieval. Index or embedding problems fall back to keyword and source-category ranking.

**Verification.** Structured extraction covers claims, reasoning, and evidence statements. It separates factual assertions from opinions, recommendations, and predictions. Stable IDs and recorded appearances connect repeated claims across speakers and rounds. Model-suggested equivalence is checked against wording overlap and guards on numbers, direction, and qualifiers. The verifier receives claim-specific excerpts in batches of up to three, with up to two targeted follow-up searches for unresolved claims. A relevance assessment and quotation validation check the supplied excerpt and stored text, returning verbatim source wording on a match. The system retains missing and unknown participant citations and records rejected verification URLs. Factual synthesis filters returned claim IDs and applies a limited guard against attributing secondary reporting to an official publisher.

**Evaluation and storage.** SQLite holds LangGraph checkpoints, both types of pending input, transcripts, evidence, and completed results. Chroma is a derived retrieval index. `evaluator.py` computes coverage as assessed distinct factual IDs divided by extracted distinct factual IDs, separately from citation validity, citation completeness, quotation grounding, and source-category signals. Insufficient-evidence results count as assessed. Legacy sessions with no claim IDs and rates with empty denominators report unavailable values. Groq reviews quality in batches of up to two rounds. Factual reviews omit balance and counterargument scores. Confidence is an uncalibrated model self-assessment.

## 3. Reliability and API

The existing Gemini and Groq model IDs are retained. `runtime.py` estimates tokens from UTF-8 size and budgets prompts, serialized schemas, fixed inputs, and reserved output. Large payloads are reduced before submission. A provider size rejection triggers a smaller payload. Transient failures have bounded retries with exponential backoff, jitter, and applicable provider delay hints. The API paces requests per process. Gemini uses HTTPX to avoid the observed aiohttp response-cleanup path. Model clients are closed at shutdown.

FastAPI retains health, create, list, detail, resume, recover, and evaluate endpoints. POST streams emit `started`, actual `node_started` and `activity` events, `node_update`, terminal events, and idle heartbeat comments. An interrupted stream can be reconciled with the checkpoint before resuming. The service reserves an execution slot per active session, caps total concurrent executions, and applies an execution deadline. Checkpoint telemetry records completed-stage durations, attempted model and search calls, and provider-reported tokens when available.

`access.py` defaults to loopback access and supports a server-side bearer token. Trusted hosts, configured CORS origins, POST body bounds, and a mutation rate limit protect the private API. Production configuration assumes one API worker and a trusted owner or group per installation behind an authenticated TLS reverse proxy.

## 4. Frontend

Vite, React, TypeScript, Tailwind, Lucide, Framer Motion, and Chart.js extend the original workspace. The UI renders the selected workflow and observed stages, clarification and moderation forms, sticky navigation, collapsible rounds, source excerpts, claim filters, citation issues, verdicts or answers, audit charts, and JSON export. `api.ts` and `sse.ts` parse fetch-based POST streams with fragmented frames and heartbeats. `useWorkspace.ts` merges updates by identity and refreshes saved state after terminal events or disconnects. Markdown drops raw HTML and remote images and restricts clickable links to HTTP(S). Browser verification covered Chrome on desktop and mobile widths. Other browsers and assistive technologies were outside the recorded checks.

## 5. Verification and benchmark results

- **Automated.** 16 backend tests passed with runtime warnings treated as errors. Six frontend tests, TypeScript checking, and the Vite production build passed. Backend cases include routing, SQLite restoration, early termination, checkpoint recovery, evidence isolation, token budgeting, and API bounds.
- **Live.** Chrome restored a legacy debate, filtered evidence, verified unavailable legacy coverage, restored a clarification after reload, and resumed it into a factual answer with no debate arguments. The restarted API served the saved factual result and its JSON export at 360 px. Local MiniLM indexing and retrieval were observed.
- **Benchmark.** Three sequential debate cases completed with keyword fallback and averaged **7.56/10 and 127.93 s**. The prior two runs averaged **7.58/10 and 93.97–105.59 s**, with two completions each. The MiniLM vehicle comparison completed in **35.01 s at 8.00/10**. The richest-country case requested clarification in **1.09 s**. Earlier attempts hit provider quota and structured-output failures. Workloads and rubrics differ.
- **Untested live.** Multi-worker operation, proxy authentication and buffering, prolonged load, cross-browser behavior, and a full debate benchmark on the final MiniLM configuration. A genuine Gemini 503 was outside the recorded live checks.

## 6. Limitations and deployment blockers

Claim extraction and substantive relevance remain model-assisted. Coverage measures the extracted set. Domain weights and grounded quotations provide signals about provenance, with accuracy assessed separately. Context compaction can omit relevant material. Provider quotas can delay or interrupt runs. Local vector isolation was tested, while production-scale retention and backup restoration remain deployment checks. A public or multi-tenant deployment requires separate authorization and session isolation design.

## 7. Setup

Use Python 3.12+, uv, and Node.js 22.12+. The root `.env` needs `GOOGLE_API_KEY`, `GROQ_API_KEY`, and `TAVILY_API_KEY`. Optional server settings are `DEBAGENTS_API_TOKEN`, `DEBAGENTS_ALLOWED_HOSTS`, `DEBAGENTS_ALLOWED_ORIGINS`, `DEBAGENTS_CHROMA_PATH`, `DEBAGENTS_RAG`, `DEBAGENTS_MAX_EXECUTIONS`, `DEBAGENTS_EXECUTION_TIMEOUT`, `DEBAGENTS_GEMINI_RPM`, and `DEBAGENTS_GROQ_RPM`. `VITE_API_BASE_URL` configures the browser endpoint. MiniLM downloads on first use. The tokenizer range is pinned for encoder compatibility.

```sh
# Repository root
uv sync --locked
uv run --no-sync uvicorn debagents.api:app --host 127.0.0.1 --port 8000 --no-proxy-headers

# Second terminal
cd frontend
npm ci
npm run dev -- --host 127.0.0.1
```

The requirements-based install is `uv venv` followed by `uv pip install -r requirements.txt -e .` and, for tests, `uv pip install pytest`. Test with `uv run --no-sync pytest -q -W error::RuntimeWarning` from the root and `npm test` plus `npm run build` from `frontend/`. See the [README](README.md) for the deployment settings and benchmark report names.
