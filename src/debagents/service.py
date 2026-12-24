import asyncio
import json
import logging
from contextlib import suppress
from time import monotonic
from anyio import CancelScope

from langgraph.types import Command

from debagents.runtime import ExecutionError
from debagents.sessions import get_interrupt, get_session_status, make_config, to_json_compatible

logger = logging.getLogger(__name__)


def sse_event(event, data):
    payload = json.dumps(to_json_compatible(data), ensure_ascii=False)
    return f"event: {event}\ndata: {payload}\n\n"


class DebateService:
    def __init__(self, graph, checkpointer, execution_timeout=900, heartbeat=12):
        self.graph = graph
        self.checkpointer = checkpointer
        self.active_sessions = set()
        self.execution_timeout = execution_timeout
        self.heartbeat = heartbeat

    async def stream_debate(self, thread_id, graph_input):
        config = make_config(thread_id)
        stream = self.graph.astream(graph_input, config=config, stream_mode=["updates", "custom"])
        pending = None
        deadline = monotonic() + self.execution_timeout
        try:
            yield sse_event("started", {"thread_id": thread_id})
            while True:
                pending = asyncio.create_task(anext(stream, None))
                while not pending.done():
                    remaining = deadline - monotonic()
                    if remaining <= 0:
                        raise ExecutionError("The execution reached its time limit. Recover it from the latest saved checkpoint.")
                    done, _ = await asyncio.wait({pending}, timeout=min(remaining, self.heartbeat))
                    if not done and monotonic() < deadline:
                        yield ": heartbeat\n\n"
                update = pending.result()
                pending = None
                if update is None:
                    break
                mode, payload = update
                if mode == "custom":
                    event = payload.get("event")
                    if event in {"node_started", "activity"}:
                        yield sse_event(event, {key: value for key, value in payload.items() if key != "event"})
                else:
                    for node, data in payload.items():
                        if node != "__interrupt__":
                            yield sse_event("node_update", {"node": node, "data": data})
            snapshot = await self.graph.aget_state(config)
            interruption = get_interrupt(snapshot)
            if interruption is not None:
                yield sse_event("awaiting_input", {"thread_id": thread_id, "interrupt": interruption})
            else:
                yield sse_event("finished", {"thread_id": thread_id, "status": get_session_status(snapshot)})
        except ExecutionError as error:
            logger.warning("Execution stopped for %s: %s", thread_id, error)
            yield sse_event("error", {"thread_id": thread_id, "message": str(error)})
        except Exception:
            logger.exception("Debate execution failed for %s", thread_id)
            yield sse_event("error", {"thread_id": thread_id,
                                     "message": "Execution failed. Reload the saved session and recover from its latest checkpoint."})
        finally:
            try:
                with CancelScope(shield=True):
                    if pending is not None:
                        pending.cancel()
                        with suppress(asyncio.CancelledError, Exception):
                            await pending
                    await stream.aclose()
            finally:
                self.active_sessions.discard(thread_id)

    async def get_snapshot(self, thread_id):
        return await self.graph.aget_state(make_config(thread_id))

    async def get_debate(self, thread_id):
        snapshot = await self.get_snapshot(thread_id)
        if not snapshot.values.get("topic"):
            return None
        return {
            "thread_id": thread_id,
            "status": get_session_status(snapshot),
            "interrupt": get_interrupt(snapshot),
            "state": to_json_compatible(snapshot.values),
        }

    def resume_input(self, response):
        return Command(resume=response.model_dump())
