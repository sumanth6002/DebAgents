
from debagents.graph import debate_graph
from debagents.state import create_initial_state


def main():
    print("\n===== DebAgents =====\n")

    topic = input("Enter your debate topic: ")

    context = input("Additional context (optional): ")

    initial_state = create_initial_state(
        topic=topic,
        context=context,
        max_rounds=2
    )

    print("\nStarting debate...\n")

    result = debate_graph.invoke(initial_state)

    print("\n===== DEBATE ARGUMENTS =====\n")

    for argument in result["arguments"]:
        print(f"\n{argument.speaker}")
        print(f"Position: {argument.position}")
        print(f"Claim: {argument.claim}")
        print(f"Reasoning: {argument.reasoning}")
        print(f"Confidence: {argument.confidence}")

    print("\n===== FINAL VERDICT =====\n")

    verdict = result["verdict"]

    print("Outcome:", verdict.outcome)
    print("Summary:", verdict.summary)
    print("Confidence:", verdict.confidence)

    print("\n===== DEBATE COMPLETED =====\n")
