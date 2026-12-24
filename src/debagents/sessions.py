import json
from uuid import UUID

from pydantic import BaseModel
from langchain_core.messages import BaseMessage

from debagents.storage import EXPORT_DIR


def make_config(thread_id: str) -> dict:

    return {
        "configurable": {
            "thread_id": thread_id
        },
        "recursion_limit": 100
    }


def get_interrupt(snapshot):

    for task in snapshot.tasks:

        for pending in task.interrupts:

            return pending.value

    return None


def get_session_status(snapshot) -> str:

    if snapshot.values.get("status") == "completed":
        return "completed"

    if get_interrupt(snapshot) is not None:
        return "awaiting_input"

    if snapshot.next:
        return "in_progress"

    return "unknown"


async def list_sessions(graph, checkpointer):

    sessions = []
    thread_ids = []
    seen_threads = set()

    # Phase 1: Collect unique thread IDs.
    async for checkpoint in checkpointer.alist(None):

        thread_id = checkpoint.config[
            "configurable"
        ]["thread_id"]

        if thread_id not in seen_threads:

            seen_threads.add(thread_id)
            thread_ids.append(thread_id)

    # Phase 2: Retrieve states after the iterator
    # has finished and released the database lock.
    for thread_id in thread_ids:

        snapshot = await graph.aget_state(
            make_config(thread_id)
        )

        state = snapshot.values

        if not state.get("topic"):
            continue

        sessions.append({
            "thread_id": thread_id,
            "topic": state["topic"],
            "status": get_session_status(snapshot),
            "current_round": state.get(
                "current_round", 0
            ),
            "max_rounds": state.get(
                "max_rounds", 0
            ),
            "updated_at": snapshot.created_at,
            "workflow": state["classification"].kind if state.get("classification") else None,
        })

    return sessions


def to_json_compatible(value):

    if isinstance(value, (BaseModel, BaseMessage)):
        return value.model_dump(mode="json")

    if isinstance(value, dict):

        return {
            key: to_json_compatible(item)
            for key, item in value.items()
        }

    if isinstance(value, (list, tuple)):

        return [
            to_json_compatible(item)
            for item in value
        ]

    return value


async def export_session(graph, thread_id: str):

    snapshot = await graph.aget_state(
        make_config(thread_id)
    )

    if not snapshot.values:
        raise ValueError("Debate session not found")

    EXPORT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    safe_id = str(UUID(thread_id))

    output_path = EXPORT_DIR / f"{safe_id}.json"

    payload = {
        "thread_id": thread_id,
        "status": get_session_status(snapshot),
        "updated_at": snapshot.created_at,
        "debate": to_json_compatible(
            snapshot.values
        )
    }

    output_path.write_text(
        json.dumps(
            payload,
            indent=2,
            ensure_ascii=False
        ),
        encoding="utf-8"
    )

    return output_path
