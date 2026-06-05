from __future__ import annotations


def _has_value(value: object) -> bool:
    if isinstance(value, str):
        stripped = value.strip()
        return bool(stripped) and stripped.lower() not in {"unknown", "not available", "none", "null", "undefined"}
    return value is not None


def build_nist_ai_rmf_mapping(assessment: dict) -> dict:
    checks = assessment["checks"]
    metadata = assessment["metadata"]

    return {
        "GOVERN 1.1 (Ownership)": {
            "status": "Pass" if _status_for_checks(checks, ["owner_present"]) == "Pass" else "Gap",
            "evidence": "Business and technical ownership metadata is defined." if _status_for_checks(checks, ["owner_present"]) == "Pass" else "Model owner information is missing.",
        },
        "GOVERN 4.1 (License/Rights)": {
            "status": _status_for_checks(checks, ["license_present"]),
            "evidence": "Model license is documented and verified." if _status_for_checks(checks, ["license_present"]) == "Pass" else "Model licensing is missing or unverified.",
        },
        "GOVERN 6.1 (Supply Chain)": {
            "status": _status_for_checks(checks, ["trusted_source", "repository_documented"]),
            "evidence": "Supply chain origin is from a trusted publisher and repository is documented." if _status_for_checks(checks, ["trusted_source", "repository_documented"]) == "Pass" else "Supply chain trust is not fully established.",
        },
        "MAP 1.1 (Intended Use)": {
            "status": "Pass" if _has_value(metadata.get("intended_use")) else "Partial",
            "evidence": "Intended use is documented." if _has_value(metadata.get("intended_use")) else "Intended use is not explicitly defined.",
        },
        "MAP 2.1 (Context & Limitations)": {
            "status": _status_for_checks(checks, ["limitations_documented", "description_present"]),
            "evidence": "Model capabilities, description, and limitations are fully documented." if _status_for_checks(checks, ["limitations_documented", "description_present"]) == "Pass" else "Model context or limitations are partially missing.",
        },
        "MEASURE 1.1 (Artifact Integrity)": {
            "status": _status_for_checks(checks, ["model_artifact_available", "checksums_match"]),
            "evidence": "Deployable artifacts are present and checksums match." if _status_for_checks(checks, ["model_artifact_available", "checksums_match"]) == "Pass" else "Artifact integrity checks failed or skipped.",
        },
        "MEASURE 2.5 (Bias Documentation)": {
            "status": "Pass" if _has_value(metadata.get("bias_assessment")) else "Partial",
            "evidence": "Responsible AI/bias assessment documentation is present." if _has_value(metadata.get("bias_assessment")) else "Responsible AI/bias documentation is missing.",
        },
        "MANAGE 1.3 (Onboarding Decision)": {
            "status": "Pass" if assessment.get("decision", {}).get("decision") in ("Approved", "Approved With Conditions") else "Partial",
            "evidence": f"Onboarding review completed with status: {assessment.get('decision', {}).get('decision')}.",
        },
        "MANAGE 4.1 (Incident Contact)": {
            "status": "Pass" if _has_value(metadata.get("contact")) else "Gap",
            "evidence": "Incident and maintenance contact information is defined." if _has_value(metadata.get("contact")) else "No incident response or maintainer contact defined.",
        },
    }


def _status_for_checks(checks: list[dict], rule_ids: list[str]) -> str:
    relevant = [check for check in checks if check.get("id") in rule_ids]
    if not relevant:
        return "Partial"
    if all(check["status"] == "PASS" for check in relevant):
        return "Pass"
    if any(check["status"] == "PASS" for check in relevant):
        return "Partial"
    return "Gap"
