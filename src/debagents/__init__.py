import asyncio
from uuid import uuid4


def collect_human_response(payload: dict):
    if payload.get("kind") == "clarification":
        print("\n===== CLARIFICATION =====")
        print(payload["question"])
        print(payload["reasoning"])
        feedback = input("Your clarification (blank to save and leave): ").strip()
        return {"action": "clarify", "feedback": feedback} if feedback else None

    print("\n===== HUMAN INTERVENTION =====")

    print(
        f"Completed round: "
        f"{payload['round']}/{payload['max_rounds']}"
    )

    print(
        "Moderator recommendation:",
        payload["recommendation"]
    )

    print("Reasoning:", payload["reasoning"])

    print("\n1. Continue debate")
    print("2. Redirect debate")
    print("3. Finish and generate verdict")
    print("4. Save and exit debate")

    while True:

        choice = input(
            "\nChoose an action: "
        ).strip()

        if choice == "1":

            return {
                "action": "continue",
                "feedback": ""
            }

        if choice == "2":

            feedback = input(
                "Enter your instructions: "
            ).strip()

            if not feedback:
                print("Instructions cannot be empty.")
                continue

            return {
                "action": "redirect",
                "feedback": feedback
            }

        if choice == "3":

            return {
                "action": "finish",
                "feedback": ""
            }

        if choice == "4":
            return None

        print("Invalid choice.")


async def execute_debate(
    graph,
    thread_id,
    graph_input
):

    from langgraph.types import Command

    from debagents.sessions import (
        make_config,
        get_interrupt
    )

    from debagents.cli_renderer import render_update

    config = make_config(thread_id)

    while True:

        async for update in graph.astream(
            graph_input,
            config=config,
            stream_mode="updates"
        ):

            for node_name, data in update.items():

                if node_name != "__interrupt__":
                    render_update(node_name, data)

        snapshot = await graph.aget_state(config)

        pending = get_interrupt(snapshot)

        if pending is None:

            if snapshot.values.get(
                "status"
            ) == "completed":

                print("\n===== INQUIRY COMPLETED =====")

            else:
                print("\nDebate execution stopped.")

            return

        response = collect_human_response(pending)

        if response is None:

            print("\nDebate saved successfully.")
            print("Session ID:", thread_id)

            return

        graph_input = Command(resume=response)


async def start_debate(graph):

    from debagents.state import create_initial_state

    topic = input(
        "\nEnter your debate topic: "
    ).strip()

    if not topic:
        print("Topic cannot be empty.")
        return

    context = input(
        "Additional context (optional): "
    ).strip()

    while True:

        raw_rounds = input(
            "Maximum debate rounds [3]: "
        ).strip()

        try:

            max_rounds = int(raw_rounds or "3")

            if 1 <= max_rounds <= 10:
                break

        except ValueError:
            pass

        print("Enter a number between 1 and 10.")

    interactive = input(
        "Enable human intervention? [Y/n]: "
    ).strip().lower() != "n"

    thread_id = str(uuid4())

    initial_state = create_initial_state(
        topic=topic,
        context=context,
        max_rounds=max_rounds,
        human_intervention_enabled=interactive
    )

    print("\nDebate session:", thread_id)
    print("\nStarting live debate...")

    await execute_debate(
        graph,
        thread_id,
        initial_state
    )


async def select_session(
    graph,
    checkpointer,
    resumable_only=False
):

    from debagents.sessions import list_sessions

    sessions = await list_sessions(
        graph,
        checkpointer
    )

    if resumable_only:

        sessions = [
            session
            for session in sessions
            if session["status"] in (
                "awaiting_input",
                "in_progress"
            )
        ]

    if not sessions:

        print("\nNo matching debate sessions.")
        return None

    print("\n===== SAVED DEBATES =====\n")

    for index, session in enumerate(
        sessions, start=1
    ):

        print(f"{index}. {session['topic']}")

        print(
            f"   Status: {session['status']} | "
            f"Rounds: {session['current_round']}/"
            f"{session['max_rounds']}"
        )

        print(
            f"   ID: {session['thread_id']}"
        )

    while True:

        choice = input(
            "\nSelect session [0 to cancel]: "
        ).strip()

        try:

            index = int(choice)

            if index == 0:
                return None

            if 1 <= index <= len(sessions):

                return sessions[index - 1][
                    "thread_id"
                ]

        except ValueError:
            pass

        print("Invalid session number.")


async def resume_debate(graph, checkpointer):

    from langgraph.types import Command

    from debagents.sessions import (
        make_config,
        get_interrupt
    )

    thread_id = await select_session(
        graph,
        checkpointer,
        resumable_only=True
    )

    if thread_id is None:
        return

    snapshot = await graph.aget_state(
        make_config(thread_id)
    )

    pending = get_interrupt(snapshot)

    if pending is not None:

        response = collect_human_response(
            pending
        )

        if response is None:
            return

        graph_input = Command(resume=response)

    else:

        graph_input = None

    await execute_debate(
        graph,
        thread_id,
        graph_input
    )


async def view_debate(graph, checkpointer):

    from debagents.sessions import (
        make_config,
        get_session_status
    )

    from debagents.cli_renderer import render_update

    thread_id = await select_session(
        graph,
        checkpointer
    )

    if thread_id is None:
        return

    snapshot = await graph.aget_state(
        make_config(thread_id)
    )

    state = snapshot.values

    print("\n===== DEBATE HISTORY =====")

    print("Topic:", state["topic"])
    print("Context:", state["context"])

    print(
        "Status:",
        get_session_status(snapshot)
    )

    if state.get("research_findings"):

        render_update(
            "researcher",
            state
        )

    for argument in state.get("arguments", []):

        render_update(
            "proponent",
            {"arguments": [argument]}
        )

    if state.get("fact_checks"):

        render_update(
            "fact_checker",
            state
        )

    if state.get("verdict"):

        render_update(
            "judge",
            state
        )

    if state.get("answer"):
        render_update("answer", state)


async def _run_application():

    from debagents.storage import open_checkpointer
    from debagents.graph import build_graph
    from debagents.sessions import export_session

    async with open_checkpointer() as checkpointer:

        graph = build_graph(checkpointer)

        while True:

            print("\n===== DebAgents =====\n")

            print("1. Start new debate")
            print("2. Resume saved debate")
            print("3. View debate history")
            print("4. Export debate as JSON")
            print("5. Exit")

            choice = input(
                "\nChoose an option: "
            ).strip()

            if choice == "1":

                await start_debate(graph)

            elif choice == "2":

                await resume_debate(
                    graph,
                    checkpointer
                )

            elif choice == "3":

                await view_debate(
                    graph,
                    checkpointer
                )

            elif choice == "4":

                thread_id = await select_session(
                    graph,
                    checkpointer
                )

                if thread_id is not None:

                    path = await export_session(
                        graph,
                        thread_id
                    )

                    print("\nExport saved to:", path)

            elif choice == "5":

                print("\nExiting DebAgents.")
                break

            else:

                print("Invalid option.")


async def run_application():
    from debagents.models import close_model_clients

    try:
        await _run_application()
    finally:
        await close_model_clients()


def main():

    try:

        asyncio.run(run_application())

    except (KeyboardInterrupt, EOFError):

        print("\nDebAgents closed.")
