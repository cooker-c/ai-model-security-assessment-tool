from __future__ import annotations


def build_nist_ai_rmf_mapping(assessment: dict) -> dict:
    checks = assessment["checks"]
    metadata = assessment["metadata"]
    risk = assessment["risk"]

    return {
        "Govern": {
            "status": _status_for_checks(checks, ["owner_present", "license_present", "version_present"]),
            "evidence": "Ownership, licensing, source, and version controls were reviewed.",
        },
        "Map": {
            "status": "Pass" if metadata.get("intended_use") or metadata.get("description") else "Partial",
            "evidence": "Intended use, description, source, and documentation context were reviewed.",
        },
        "Measure": {
            "status": "Partial" if risk.get("overall_level") != "Low" else "Pass",
            "evidence": "Weighted domain scoring and artifact checks were performed.",
        },
        "Manage": {
            "status": "Pass" if assessment.get("decision", {}).get("decision") else "Partial",
            "evidence": "An onboarding decision and remediation recommendations were generated.",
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
