from __future__ import annotations

from pathlib import Path


def generate_markdown_report(assessment: dict) -> str:
    metadata = assessment["metadata"]
    checks = assessment["checks"]
    risk = assessment["risk"]

    model_name = metadata.get("model_name") or "Unknown"
    version = metadata.get("version") or "Unknown"
    findings = [check["finding"] for check in checks if not check["passed"]]
    recommendations = [check["recommendation"] for check in checks if not check["passed"]]

    checklist_lines = [f"[{'PASS' if check['passed'] else 'FAIL'}] {check['label']}" for check in checks]
    finding_lines = [f"- {finding}" for finding in findings] or ["- No findings"]
    recommendation_lines = [f"- {recommendation}" for recommendation in recommendations] or ["- No recommendations"]

    return "\n".join(
        [
            "# MODEL SECURITY ASSESSMENT REPORT",
            "",
            f"Model: {model_name}",
            f"Version: {version}",
            "",
            "## Checklist",
            *checklist_lines,
            "",
            f"Risk Level: {risk['level']}",
            f"Risk Score: {risk['score']}",
            "",
            "## Findings",
            *finding_lines,
            "",
            "## Recommendations",
            *recommendation_lines,
            "",
            "## Final Decision",
            risk["decision"],
            "",
        ]
    )


def save_report(report: str, output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(report, encoding="utf-8")
