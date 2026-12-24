# DebAgents

DebAgents is a local research and debate workspace. It routes questions to factual research, a six-agent debate, or a saved clarification request. The React workspace shows live execution, preserves session history, and links assessed claims to the exact excerpts used to verify them.

## Architecture

- **Routing.** A structured classifier chooses the workflow. Factual inquiries run research, evidence review, fact-checking, and answer synthesis. Debatable propositions use Researcher → Proponent → Opponent → Fact-checker → Moderator → Judge. The Moderator can send an interactive debate back for another round or pause it for user input. Ambiguous queries checkpoint a clarification interrupt and return to routing after the user replies.
- **Research.** The Researcher plans bounded searches and calls Tavily through the existing MCP stdio server. Original excerpts and source URLs remain in the checkpoint. Chroma persists overlapping evidence windows with session metadata. Local MiniLM embeddings, lexical relevance, and a domain category signal rank evidence for each query or claim. Repeated windows reuse their indexed vectors. Keyword retrieval takes over if local embeddings or indexing are unavailable. [Chroma persistent clients](https://docs.trychroma.com/docs/run-chroma/clients?lang=python)
- **Verification.** The fact-checker extracts atomic assertions, gives recurring factual claims stable IDs, and tracks their speakers and rounds. It evaluates each against relevant excerpts and can run two targeted MCP searches per round. Grounding checks retain the verbatim source text and its URL. Participant citation issues remain in the transcript. Domain categories are heuristic signals, and quotation grounding measures an excerpt match.
- **Persistence and transport.** LangGraph stores state and pending input in SQLite. FastAPI retains the debate endpoints and streams POST responses as SSE. Streams send `started`, actual `node_started` and `activity` updates, `node_update`, and a terminal `awaiting_input`, `finished`, or `error`. Idle streams emit heartbeat comments. The browser reconciles terminal and disconnected runs with the saved checkpoint and can recover from it.
- **Model reliability.** The existing Gemini and Groq model IDs are retained. Provider-specific context budgets reserve space for prompts, schemas, and output. Requests use bounded retries, jitter, request pacing, and a reduced context after a size rejection. Stage timing and model/tool calls are measured on the server. Token counts are shown when the provider reports them. [Groq structured outputs](https://console.groq.com/docs/structured-outputs)

## Run locally

Requires Python 3.12+, uv, Node.js 22.12+, and existing Gemini, Groq, and Tavily access. In the root `.env` set `GOOGLE_API_KEY`, `GROQ_API_KEY`, and `TAVILY_API_KEY`.

```sh
uv sync --locked
uv run --no-sync uvicorn debagents.api:app --host 127.0.0.1 --port 8000 --no-proxy-headers
```

For a requirements-based environment, use `uv venv` followed by `uv pip install -r requirements.txt -e .`. Install `pytest` in that environment to run the tests. The first MiniLM use downloads the ONNX model to the local Chroma cache. You can warm it before serving traffic with `uv run --no-sync python -c "from debagents.retrieval import embed_query; embed_query('warmup')"`.

In a second terminal:

```sh
cd frontend
npm ci
npm run dev -- --host 127.0.0.1
```

Open [DebAgents](http://127.0.0.1:5173). Set `VITE_API_BASE_URL` in `frontend/.env.local` to change the API location. The default is `http://127.0.0.1:8000`. The CLI remains available as `uv run --no-sync debagents`.

## Deployment configuration

Deploy one API worker per local checkpoint and Chroma store. Keep `data/` writable and backed up. Keep provider keys and any API bearer token on the server.

| Setting | Default or purpose |
| --- | --- |
| `DEBAGENTS_API_TOKEN` | Optional server-side bearer secret of at least 32 bytes. Without it, the API accepts loopback clients only. |
| `DEBAGENTS_ALLOWED_HOSTS` | Comma-separated trusted hostnames. Defaults to `127.0.0.1,localhost`. |
| `DEBAGENTS_ALLOWED_ORIGINS` | Comma-separated frontend origins. Defaults to supported local development origins. |
| `DEBAGENTS_CHROMA_PATH` | Evidence index path. Defaults to `data/chroma`. |
| `DEBAGENTS_RAG=off` | Use only keyword and source-category retrieval. |
| `DEBAGENTS_MAX_EXECUTIONS` | Maximum simultaneous executions and evaluations per API process. Defaults to 2. |
| `DEBAGENTS_EXECUTION_TIMEOUT` | Seconds per streamed execution. Defaults to 900. |
| `DEBAGENTS_GEMINI_RPM` and `DEBAGENTS_GROQ_RPM` | Per-process request limits. Default to 12 and 25. Set them within the provider quota shared by your processes. |

For a hosted workspace, use a private, authenticated TLS reverse proxy. Serve the built frontend and proxy `/api` to the loopback API with the prefix stripped and the bearer token injected server-side. Build with `VITE_API_BASE_URL=/api`, allow the frontend host and origin, and disable proxy response buffering for SSE. The API bounds mutation request bodies and request starts. Session history is shared within an installation, so use one trusted owner or group per instance.

## Evaluation and verification

The deterministic audit measures distinct assessed factual IDs over extracted factual IDs, valid citation URLs over supplied URLs, and evidence statements that link to a retrieved source. It reports quotation grounding and a source-category signal separately. Missing denominators appear as unavailable, including claim coverage in legacy checkpoints. The LLM rubric scores reasoning and evidence use in bounded round batches, without rewarding opposition to established facts or penalizing unseen material. Model confidence is an uncalibrated self-assessment.

```sh
uv run --no-sync pytest -q
cd frontend
npm test
npm run build
```

Run one optional live benchmark pass with `uv run --no-sync python -m debagents.benchmark`. Use `--case NAME` for specific cases. Reports are written under `exports/`. The included cases cover a vehicle-size comparison, a clarification about the richest country, and debates on nuclear power, classroom AI, and AI-content regulation.

| Live case | Outcome | Execution | Subjective score |
| --- | --- | ---: | ---: |
| Average car vs. Airbus plane | Factual answer with MiniLM retrieval | 35.01 s | 8.00/10 |
| Richest country | Clarification requested | 1.09 s | Unavailable |
| Expand nuclear energy | Completed debate | 157.08 s | 7.50/10 |
| Replace classroom teaching with AI | Completed debate | 121.27 s | 7.67/10 |
| Regulate AI-generated content | Completed debate | 105.45 s | 7.50/10 |

The three completed debate cases averaged **7.56/10 and 127.93 s**. Two earlier benchmark runs averaged **7.58/10 and 93.97–105.59 s**, each with two of three cases completing. These samples differ in completed cases, claim-verification work, rubric, and provider load. The upgraded debate numbers came from the sequential retry with keyword fallback. A separate MiniLM-enabled retry completed the factual comparison and logged ten vector queries. The live browser also restored a clarification request and resumed it into a factual answer.

The first parallel pass hit Gemini quota responses on the three debates and a rejected structured response on the vehicle comparison. Those failures and the vehicle case’s intermediate invalid-response result are preserved in the benchmark exports. Reports from this run are `benchmark_adaptive_20261224_075421.json`, `benchmark_adaptive_20261224_080451.json`, and `benchmark_adaptive_20261224_080617.json`.

## Limits

Source rankings and claim matching are heuristic. Models can miss important assertions or misinterpret otherwise grounded quotations. Local MiniLM is an English-oriented retriever, and the cached evidence contains only material actually retrieved for that session. Provider load, account quotas, and available source excerpts affect completion time and quality. A saved checkpoint can resume after transient failures. SQLite and Chroma are local stores for a single API worker.
