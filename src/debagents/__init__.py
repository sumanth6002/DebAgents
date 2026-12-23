import asyncio
from uuid import uuid4


def collect_human_response(payload: dict) -> dict:

    print("\n===== HUMAN INTERVENTION =====")

    print(
        f"Completed round: "
        f"{payload['round']}/{payload['max_rounds']}"
    )

    print(
        "Moderator recommendation:",
        payload["recommendation"]
    )

    print("\n1. Continue debate")
    print("2. Redirect debate")
    print("3. Finish and generate verdict")

    while True:

        choice = input("\nChoose an action: ").strip()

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

        print("Invalid choice. Enter 1, 2 or 3.")


async def run_debate():

    from langgraph.types import Command

    from debagents.graph import debate_graph
    from debagents.state import create_initial_state
    from debagents.cli_renderer import render_update

    print("\n===== DebAgents =====\n")

    topic = input("Enter your debate topic: ").strip()

    if not topic:
        print("Debate topic cannot be empty.")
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

    initial_state = create_initial_state(
        topic=topic,
        context=context,
        max_rounds=max_rounds,
        human_intervention_enabled=interactive
    )

    thread_id = str(uuid4())

    config = {
        "configurable": {
            "thread_id": thread_id
        },
        "recursion_limit": 100
    }

    print("\nDebate session:", thread_id)
    print("\nStarting live debate...\n")

    graph_input = initial_state

    while True:

        pending_interrupt = None

        async for update in debate_graph.astream(
            graph_input,
            config=config,
            stream_mode="updates"
        ):

            for node_name, data in update.items():

                if node_name == "__interrupt__":

                    pending_interrupt = data[0].value

                else:

                    render_update(node_name, data)

        if pending_interrupt is None:
            break

        response = collect_human_response(
            pending_interrupt
        )

        graph_input = Command(
            resume=response
        )

    print("\n===== DEBATE COMPLETED =====")


def main():

    try:
        asyncio.run(run_debate())

    except (KeyboardInterrupt, EOFError):

        print("\nDebate session closed.")