from debagents.fact_checker import validate_report
from debagents.schemas import ClaimVerification, EvidenceReference, FactCheckReport


def test_quote_restores_original_text_and_rejects_irrelevant_quotes():
    source = {"url": "https://airbus.com/technical", "content":
              "The A320 measures 37.57 metres long.\nCabin crews should always double-check passenger manifests."}
    report = FactCheckReport(round_number=1, summary="", verifications=[
        ClaimVerification(speaker="Researcher", claim="A320 length is 37.57 metres", verdict="supported",
                          reasoning="Airbus specification", evidence_references=[
                              EvidenceReference(source_url=source["url"], quote="the a320 measures 37.57 metres long.")]),
        ClaimVerification(speaker="Researcher", claim="The engine produces thrust", verdict="supported",
                          reasoning="Wrong excerpt", evidence_references=[
                              EvidenceReference(source_url=source["url"], quote="Cabin crews should always double-check passenger manifests.")]),
    ])
    validate_report(report, [source])
    assert report.verifications[0].evidence_references[0].quote == "The A320 measures 37.57 metres long."
    assert report.verifications[1].verdict == "insufficient_evidence"
    assert report.verifications[1].rejected_source_urls == [source["url"]]
    assert report.downgraded_count == 1
