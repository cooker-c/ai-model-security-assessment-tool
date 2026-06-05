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
    source_trust_level = source_analysis.get("trust_level") or source_analysis.get("classification")
    governance_readiness = completeness.get("governance_readiness", {})
    critical_missing = set(governance_readiness.get("critical_missing", []))

    if {"Owner", "License", "Source"}.issubset(critical_missing):
        decision = "Rejected"
        rationale = "Critical governance metadata is missing for owner, license, and source, so the model cannot be onboarded automatically."
    elif {"Owner", "License"}.issubset(critical_missing):
        decision = "Requires Security Review"
        rationale = "Although metadata may exist, both ownership and licensing are missing, preventing automatic onboarding approval."
    elif source_trust_level == "Untrusted" or (source_trust_level == "Unknown" and security_findings):
        decision = "Rejected"
        rationale = "The model has unresolved source trust concerns combined with security artifact findings."
    elif security_findings or len(high_findings) >= 3 or risk.get("overall_level") == "High":
        decision = "Requires Security Review"
        rationale = "The assessment identified high-impact findings that require analyst review before onboarding."
    elif source_trust_level == "Unknown" or completeness.get("percentage", 0) < 70:
        decision = "Requires Security Review"
        rationale = "The assessment does not have enough trusted source or metadata evidence for direct approval."
    elif critical_missing:
        decision = "Approved With Conditions"
        rationale = "The model has a critical governance warning that must be remediated before production onboarding."
    elif failed_checks:
        decision = "Approved With Conditions"
        rationale = "The model can proceed if the documented gaps are remediated before production use."
    elif confidence.get("level") == "High Confidence":
        decision = "Approved"
        rationale = "The model has trusted source evidence, sufficient onboarding metadata, and no open findings."
    else:
        decision = "Approved With Conditions"
        rationale = "The model has no blocking findings, but confidence is not high enough for unconditional approval."

    return {
        "decision": decision,
        "rationale": rationale,
    }
