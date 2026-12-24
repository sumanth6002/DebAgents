import asyncio
import os
from contextlib import asynccontextmanager
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import StreamingResponse

from debagents.access import ApiAccess, LOCAL_ORIGINS, setting_list
from debagents.api_schemas import CreateDebateRequest, ResumeDebateRequest
from debagents.evaluator import evaluate_debate
from debagents.graph import build_graph
from debagents.models import close_model_clients
from debagents.runtime import ExecutionError
from debagents.service import DebateService
from debagents.sessions import get_interrupt, get_session_status, list_sessions
from debagents.state import create_initial_state
from debagents.storage import open_checkpointer


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with open_checkpointer() as checkpointer:
        app.state.service = DebateService(
            build_graph(checkpointer), checkpointer,
            execution_timeout=int(os.getenv("DEBAGENTS_EXECUTION_TIMEOUT", "900")),
        )
        try:
            yield
        finally:
            await close_model_clients()


app = FastAPI(title="DebAgents API", description="Adaptive inquiry and verification engine",
              version="0.2.0", lifespan=lifespan)
api_token = os.getenv("DEBAGENTS_API_TOKEN") or None
if api_token and len(api_token.encode()) < 32:
    raise RuntimeError("DEBAGENTS_API_TOKEN must contain at least 32 bytes.")
origins = setting_list("DEBAGENTS_ALLOWED_ORIGINS", LOCAL_ORIGINS)
app.add_middleware(ApiAccess, allowed_origins=origins, token=api_token)
app.add_middleware(CORSMiddleware, allow_origins=origins, allow_credentials=False,
                   allow_methods=["GET", "POST"], allow_headers=["Content-Type", "Authorization"])
app.add_middleware(TrustedHostMiddleware, allowed_hosts=setting_list("DEBAGENTS_ALLOWED_HOSTS", ("127.0.0.1", "localhost")))
max_executions = max(1, int(os.getenv("DEBAGENTS_MAX_EXECUTIONS", "2")))


def get_service(request):
    return request.app.state.service


def reserve(service, thread_id):
    if thread_id in service.active_sessions:
        raise HTTPException(409, "This inquiry is already running.")
    if len(service.active_sessions) >= max_executions:
        raise HTTPException(429, "The server is at its execution limit. Try again after an active run settles.")
    service.active_sessions.add(thread_id)


def stream_response(service, thread_id, graph_input):
    reserve(service, thread_id)
    return StreamingResponse(service.stream_debate(thread_id, graph_input), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache, no-transform", "X-Accel-Buffering": "no",
                                      "X-Thread-ID": thread_id})


async def require_snapshot(service, thread_id):
    if len(thread_id) > 80:
        raise HTTPException(404, "Debate not found.")
    snapshot = await service.get_snapshot(thread_id)
    if not snapshot.values.get("topic"):
        raise HTTPException(404, "Debate not found.")
    return snapshot


@app.get("/health")
async def health():
    return {"status": "healthy"}


@app.post("/debates")
async def create_debate(body: CreateDebateRequest, request: Request):
    service = get_service(request)
    state = create_initial_state(**body.model_dump())
    return stream_response(service, str(uuid4()), state)


@app.get("/debates")
async def get_debates(request: Request):
    service = get_service(request)
    return await list_sessions(service.graph, service.checkpointer)


@app.get("/debates/{thread_id}")
async def get_debate(thread_id: str, request: Request):
    debate = await get_service(request).get_debate(thread_id) if len(thread_id) <= 80 else None
    if debate is None:
        raise HTTPException(404, "Debate not found.")
    return debate


@app.post("/debates/{thread_id}/resume")
async def resume_debate(thread_id: str, body: ResumeDebateRequest, request: Request):
    service = get_service(request)
    if thread_id in service.active_sessions:
        raise HTTPException(409, "This inquiry is already running.")
    snapshot = await require_snapshot(service, thread_id)
    pending = get_interrupt(snapshot)
    if pending is None:
        raise HTTPException(409, "This inquiry is not awaiting human input.")
    if (pending.get("kind") == "clarification") != (body.action == "clarify"):
        raise HTTPException(422, "This response does not match the pending input.")
    return stream_response(service, thread_id, service.resume_input(body))


@app.post("/debates/{thread_id}/recover")
async def recover_debate(thread_id: str, request: Request):
    service = get_service(request)
    snapshot = await require_snapshot(service, thread_id)
    if get_session_status(snapshot) != "in_progress":
        raise HTTPException(409, "This inquiry cannot be recovered.")
    return stream_response(service, thread_id, None)


@app.post("/debates/{thread_id}/evaluate")
async def evaluate(thread_id: str, request: Request):
    service = get_service(request)
    snapshot = await require_snapshot(service, thread_id)
    if snapshot.values.get("status") != "completed":
        raise HTTPException(409, "This inquiry is not completed.")
    reserve(service, thread_id)
    try:
        async with asyncio.timeout(240):
            return await evaluate_debate(snapshot.values)
    except ExecutionError as error:
        raise HTTPException(503, str(error)) from error
    except TimeoutError as error:
        raise HTTPException(504, "Evaluation reached its time limit. Retry when the provider is available.") from error
    finally:
        service.active_sessions.discard(thread_id)
