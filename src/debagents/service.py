import asyncio
import json
import logging

from langgraph.types import Command

from debagents.sessions import (
    make_config,
    get_interrupt,
    get_session_status,
    to_json_compatible
)


logger = logging.getLogger(__name__)


def sse_event(event: str, data) -> str:

    payload = json.dumps(
        to_json_compatible(data),
        ensure_ascii=False
    )

    return f"event: {event}\ndata: {payload}\n\n"


class DebateService:

    def __init__(self, graph, checkpointer):

        self.graph = graph
        self.checkpointer = checkpointer
        self.active_sessions = set()


    async def stream_debate(
        self,
        thread_id,
        graph_input
    ):

        config = make_config(thread_id)

        try:

            yield sse_event(
                "started",
                {"thread_id": thread_id}
            )

            async for update in self.graph.astream(
                graph_input,
                config=config,
                stream_mode="updates"
            ):

                for node_name, data in update.items():

                    if node_name == "__interrupt__":
                        continue

                    yield sse_event(
                        "node_update",
                        {
                            "node": node_name,
                            "data": data
                        }
                    )

            snapshot = await self.graph.aget_state(
                config
            )

            pending = get_interrupt(snapshot)

            if pending is not None:

                yield sse_event(
                    "awaiting_input",
                    {
                        "thread_id": thread_id,
                        "interrupt": pending
                    }
                )

            else:

                yield sse_event(
                    "finished",
                    {
                        "thread_id": thread_id,
                        "status": get_session_status(
                            snapshot
                        )
                    }
                )

        except asyncio.CancelledError:

            raise

        except Exception:

            logger.exception(
                "Debate execution failed"
            )

            yield sse_event(
                "error",
                {
                    "message": "Debate execution failed.",
                    "thread_id": thread_id
                }
            )

        finally:

            self.active_sessions.discard(
                thread_id
            )


    async def get_snapshot(self, thread_id):

        return await self.graph.aget_state(
            make_config(thread_id)
        )


    async def get_debate(self, thread_id):

        snapshot = await self.get_snapshot(
            thread_id
        )

        if not snapshot.values.get("topic"):
            return None

        return {
            "thread_id": thread_id,
            "status": get_session_status(snapshot),
            "interrupt": get_interrupt(snapshot),
            "state": to_json_compatible(
                snapshot.values
            )
        }


    def resume_input(self, response):

        return Command(
            resume=response.model_dump()
        )