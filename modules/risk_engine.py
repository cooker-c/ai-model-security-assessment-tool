from __future__ import annotations


SEVERITY_POINTS = {
    "low": 1,
    "medium": 2,
    "high": 4,
    "critical": 8,
}


def calculate_risk(checks: list[dict]) -> dict:
    failed_checks = [check for check in checks if not check["passed"]]
    score = sum(SEVERITY_POINTS.get(check["severity"], 1) for check in failed_checks)

    if score >= 12:
        level = "Critical"
        decision = "REJECTED"
    elif score >= 8:
        level = "High"
        decision = "REQUIRES SECURITY REVIEW"
    elif score >= 3:
        level = "Medium"
        decision = "APPROVED WITH CONDITIONS"
    else:
        level = "Low"
        decision = "APPROVED"

    return {"score": score, "level": level, "decision": decision}
