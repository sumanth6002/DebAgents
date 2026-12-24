from debagents.evidence import (
    extract_urls,
    quote_exists,
    classify_source,
    audit_evidence
)

from debagents.schemas import (
    DebateArgument,
    ClaimVerification,
    EvidenceReference,
    FactCheckReport
)

from debagents.fact_checker import validate_report


def test_evidence_audit():

    url = "https://www.who.int/example"

    quote = (
        "Air pollution causes significant "
        "public health risks."
    )

    sources = [
        {
            "url": url,
            "content": quote
        }
    ]

    assert extract_urls(
        f"Source: {url}"
    ) == [url]

    assert quote_exists(
        quote,
        quote.upper()
    )

    assert not quote_exists(
        "This quotation does not exist.",
        quote
    )

    assert classify_source(
        url
    ) == "institutional"

    assert classify_source(
        "https://who.int.example.com"
    ) == "unknown"

    argument = DebateArgument(
        speaker="Proponent",
        position="support",
        claim="Air pollution affects health.",
        reasoning="Evidence supports this claim.",
        evidence=[
            url,
            "https://example.com/unknown"
        ],
        round_number=1,
        confidence=0.8
    )

    metrics = audit_evidence({
        "arguments": [argument],
        "research_sources": sources
    })

    assert metrics[
        "citation_validity_rate"
    ] == 0.5

    report = FactCheckReport(

        round_number=1,

        summary="Test report",

        verifications=[

            ClaimVerification(

                speaker="Proponent",

                claim="Air pollution affects health.",

                verdict="supported",

                reasoning="Valid quotation.",

                evidence_references=[

                    EvidenceReference(
                        source_url=url,
                        quote=quote
                    )
                ]
            ),

            ClaimVerification(

                speaker="Opponent",

                claim="An unsupported claim.",

                verdict="supported",

                reasoning="Invalid quotation.",

                evidence_references=[

                    EvidenceReference(
                        source_url=url,
                        quote=(
                            "This quotation "
                            "was fabricated."
                        )
                    )
                ]
            )
        ]
    )

    validated = validate_report(
        report,
        sources
    )

    assert validated.verifications[
        0
    ].verdict == "supported"

    assert validated.verifications[
        1
    ].verdict == "insufficient_evidence"

    assert not validated.verifications[
        1
    ].source_urls

    print("URL extraction passed.")
    print("Quotation matching passed.")
    print("Domain classification passed.")
    print("Citation auditing passed.")
    print("Fabricated quotation detection passed.")
    print("All evidence tests passed.")


if __name__ == "__main__":

    test_evidence_audit()