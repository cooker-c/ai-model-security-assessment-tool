from __future__ import annotations


SEVERITY_POINTS = {
    "LOW": 1,
    "MEDIUM": 3,
    "HIGH": 5,
    "CRITICAL": 8,
}


def calculate_risk(checks: list[dict]) -> dict:
    failed_checks = [check for check in checks if check["status"] == "FAIL"]
    domain_scores: dict[str, int] = {
        "Governance": 0,
        "Documentation": 0,
        "Supply Chain": 0,
        "Security": 0,
    }

    for check in failed_checks:
        category = check.get("category", "Governance")
        severity = check.get("severity", "LOW").upper()
        domain_scores[category] = domain_scores.get(category, 0) + SEVERITY_POINTS.get(severity, 1)

    score = sum(domain_scores.values())

    has_critical = any(check.get("severity") == "CRITICAL" for check in failed_checks)

    if score >= 20 or domain_scores.get("Security", 0) >= 8 or has_critical:
        level = "High"
    elif score >= 8:
        level = "Medium"
    else:
        level = "Low"

    return {
        "overall_score": score,
        "overall_level": level,
        "domain_scores": domain_scores,
        "domain_levels": {
            domain: _domain_level(domain_score)
            for domain, domain_score in domain_scores.items()
        },
    }


def _domain_level(score: int) -> str:
    if score >= 8:
        return "High"
    if score >= 3:
        return "Medium"
    return "Low"
