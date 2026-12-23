from contextlib import asynccontextmanager
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse

from debagents.storage import open_checkpointer
from debagents.graph import build_graph
from debagents.state import create_initial_state

from debagents.sessions import (
    list_sessions,
    get_interrupt,
    get_session_status
)

from debagents.api_schemas import (
    CreateDebateRequest,
    ResumeDebateRequest
)

from debagents.service import DebateService
from debagents.evaluator import evaluate_debate


@asynccontextmanager
async def lifespan(app: FastAPI):

    async with open_checkpointer() as checkpointer:

        graph = build_graph(checkpointer)

        app.state.service = DebateService(
            graph,
            checkpointer
        )

        yield


app = FastAPI(
    title="DebAgents API",
    description="Multi-agent debate and verification engine",
    version="0.1.0",
    lifespan=lifespan
)


app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://localhost:5173",
        "http://127.0.0.1:5173"
    ],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"]
)


def get_service(request: Request):

    return request.app.state.service


def stream_response(service, thread_id, graph_input):

    if thread_id in service.active_sessions:

        raise HTTPException(
            status_code=409,
            detail="Debate is already running."
        )

    service.active_sessions.add(thread_id)

    return StreamingResponse(
        service.stream_debate(
            thread_id,
            graph_input
        ),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
            "X-Thread-ID": thread_id
        }
    )


@app.get("/health")
async def health():

    return {"status": "healthy"}


@app.post("/debates")
async def create_debate(
    body: CreateDebateRequest,
    request: Request
):

    service = get_service(request)

    thread_id = str(uuid4())

    state = create_initial_state(
        topic=body.topic,
        context=body.context,
        max_rounds=body.max_rounds,
        human_intervention_enabled=(
            body.human_intervention_enabled
        )
    )

    return stream_response(
        service,
        thread_id,
        state
    )


@app.get("/debates")
async def get_debates(request: Request):

    service = get_service(request)

    return await list_sessions(
        service.graph,
        service.checkpointer
    )


@app.get("/debates/{thread_id}")
async def get_debate(
    thread_id: str,
    request: Request
):

    service = get_service(request)

    debate = await service.get_debate(
        thread_id
    )

    if debate is None:

        raise HTTPException(
            status_code=404,
            detail="Debate not found."
        )

    return debate


@app.post("/debates/{thread_id}/resume")
async def resume_debate(
    thread_id: str,
    body: ResumeDebateRequest,
    request: Request
):

    service = get_service(request)

    if thread_id in service.active_sessions:

        raise HTTPException(
            status_code=409,
            detail="Debate is already running."
        )

    snapshot = await service.get_snapshot(
        thread_id
    )

    if not snapshot.values.get("topic"):

        raise HTTPException(
            status_code=404,
            detail="Debate not found."
        )

    if get_interrupt(snapshot) is None:

        raise HTTPException(
            status_code=409,
            detail="Debate is not awaiting human input."
        )

    return stream_response(
        service,
        thread_id,
        service.resume_input(body)
    )


@app.post("/debates/{thread_id}/recover")
async def recover_debate(
    thread_id: str,
    request: Request
):

    service = get_service(request)

    snapshot = await service.get_snapshot(
        thread_id
    )

    if not snapshot.values.get("topic"):

        raise HTTPException(
            status_code=404,
            detail="Debate not found."
        )

    if (
        get_session_status(snapshot)
        != "in_progress"
    ):

        raise HTTPException(
            status_code=409,
            detail="Debate cannot be recovered."
        )

    return stream_response(
        service,
        thread_id,
        None
    )


@app.post("/debates/{thread_id}/evaluate")
async def evaluate(
    thread_id: str,
    request: Request
):

    service = get_service(request)

    snapshot = await service.get_snapshot(
        thread_id
    )

    if not snapshot.values.get("topic"):

        raise HTTPException(
            status_code=404,
            detail="Debate not found."
        )

    if snapshot.values.get("status") != "completed":

        raise HTTPException(
            status_code=409,
            detail="Debate is not completed."
        )

    return await evaluate_debate(
        snapshot.values
    )