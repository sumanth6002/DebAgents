
from debagents.graph import debate_graph
from debagents.state import create_initial_state


def main():
    print("\n===== DebAgents =====\n")

    topic = input("Enter your debate topic: ")
    context = input("Additional context (optional): ")

    initial_state = create_initial_state(
        topic=topic,
        context=context,
        max_rounds=4
    )

    print("\nStarting live debate...\n")

    for update in debate_graph.stream(
        initial_state,
        stream_mode="updates"
    ):
        for node_name, data in update.items():

            if node_name in ["proponent", "opponent"]:

                for argument in data["arguments"]:
                    print(f"\n{'=' * 50}")
                    print(f"ROUND {argument.round_number}")
                    print(f"Speaker: {argument.speaker}")
                    print(f"Position: {argument.position}")
                    print(f"\nClaim: {argument.claim}")
                    print(f"\nReasoning: {argument.reasoning}")
                    print(f"\nConfidence: {argument.confidence}")

                    if argument.evidence:
                        print("\nEvidence (unverified):")

                        for evidence in argument.evidence:
                            print(f"- {evidence}")

            elif node_name == "moderator":

                decision = data["moderator_decision"]

                print("\n--- MODERATOR ---")
                print("Decision:", decision.decision)
                print("Reasoning:", decision.reasoning)

                if decision.next_round_focus:
                    print("Next focus:", decision.next_round_focus)

            elif node_name == "judge":

                verdict = data["verdict"]

                print("\n===== FINAL VERDICT =====")
                print("Outcome:", verdict.outcome)
                print("Summary:", verdict.summary)
                print("Confidence:", verdict.confidence)

                print("\nStrongest arguments:")
                for argument in verdict.strongest_arguments:
                    print(f"- {argument}")

                print("\nUnresolved questions:")
                for question in verdict.unresolved_questions:
                    print(f"- {question}")

    print("\n===== DEBATE COMPLETED =====\n")
