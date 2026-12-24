def render_update(node_name: str, data: dict):
    if node_name == "classifier":
        classification = data["classification"]
        print(f"\nWorkflow: {classification.kind}")
        print(classification.reasoning)
        for assumption in classification.assumptions:
            print(f"Assumption: {assumption}")

    elif node_name == "answer":
        answer = data["answer"]
        print("\n===== ANSWER =====\n")
        print(answer.summary)
        for limitation in answer.limitations:
            print(f"- {limitation}")

    elif node_name == "researcher":

        print("\n===== RESEARCH FINDINGS =====\n")
        print(data["research_findings"])

        print("\n===== RETRIEVED SOURCES =====\n")

        for index, source in enumerate(
            data["research_sources"], start=1
        ):
            print(
                f"{index}. "
                f"{source.get('title', 'Untitled')}"
            )
            print(f"   {source['url']}")

    elif node_name in ("proponent", "opponent"):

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


    elif node_name == "fact_checker":

        if "research_sources" in data:

            print(
                "\nTotal accumulated research sources:",
                len(data["research_sources"])
            )

        for report in data["fact_checks"]:

            print("\n===== FACT-CHECK REPORT =====")
            print(f"Round: {report.round_number}")

            for verification in report.verifications:

                print(f"\nSpeaker: {verification.speaker}")
                print(f"Claim: {verification.claim}")
                print(f"Verdict: {verification.verdict}")
                print(f"Reasoning: {verification.reasoning}")

                if verification.source_urls:

                    print("Sources:")

                    for url in verification.source_urls:
                        print(f"- {url}")

            print(f"\nSummary: {report.summary}")


    elif node_name == "moderator":

        decision = data["moderator_decision"]

        print("\n--- MODERATOR ---")
        print("Decision:", decision.decision)
        print("Reasoning:", decision.reasoning)

        if decision.next_round_focus:
            print("Next focus:", decision.next_round_focus)


    elif node_name == "human_input":

        print("\n===== HUMAN DECISION =====")
        print("Action:", data["human_action"])

        if data["moderator_feedback"]:
            print("Feedback:", data["moderator_feedback"])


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
