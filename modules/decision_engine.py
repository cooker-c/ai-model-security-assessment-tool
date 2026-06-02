from __future__ import annotations


def determine_onboarding_decision(
    checks: list[dict],
    risk: dict,
    completeness: dict,
    confidence: dict,
    source_analysis: dict,
) -> dict:
    failed_checks = [check for check in checks if check["status"] == "FAIL"]
    security_findings = [
        check for check in failed_checks
        if check["category"] == "Security" and check["id"] != "model_artifact_available"
    ]
    high_findings = [check for check in failed_checks if check["severity"] == "HIGH"]
    source_classification = source_analysis.get("classification")

    if source_classification == "Untrusted" or (source_classification == "Unknown" and security_findings):
        decision = "Rejected"
        rationale = "The model has unresolved source trust concerns combined with security artifact findings."
    elif security_findings or len(high_findings) >= 3 or risk.get("overall_level") == "High":
        decision = "Requires Security Review"
        rationale = "The assessment identified high-impact findings that require analyst review before onboarding."
    elif source_classification == "Unknown" or completeness.get("percentage", 0) < 70:
        decision = "Requires Security Review"
        rationale = "The assessment does not have enough trusted source or metadata evidence for direct approval."
    elif failed_checks:
        decision = "Approved With Conditions"
        rationale = "The model can proceed if the documented gaps are remediated before production use."
    elif confidence.get("level") == "High Confidence":
        decision = "Approved"
        rationale = "The model has trusted source evidence, complete metadata, and no open findings."
    else:
        decision = "Approved With Conditions"
        rationale = "The model has no blocking findings, but confidence is not high enough for unconditional approval."

    return {
        "decision": decision,
        "rationale": rationale,
    }
