from __future__ import annotations

from pathlib import Path


def generate_markdown_report(assessment: dict) -> str:
    metadata = assessment["metadata"]
    checks = assessment["checks"]
    risk = assessment["risk"]
    completeness = assessment["metadata_completeness"]
    confidence = assessment["confidence"]
    source_analysis = assessment["source_analysis"]
    decision = assessment["decision"]

    model_name = metadata.get("model_name") or "Unknown"
    version = metadata.get("version") or "Unknown"
    discovery = metadata.get("discovery", {})
    failed_checks = [check for check in checks if check["status"] == "FAIL"]

    domain_lines = [
        f"- {domain}: {risk['domain_levels'][domain]} ({score})"
        for domain, score in risk["domain_scores"].items()
    ]
    checklist_lines = [
        f"[{check['status']}] {check['category']} - {check['label']}"
        for check in checks
    ]
    finding_lines = _format_findings(failed_checks)
    recommendation_lines = _format_recommendations(failed_checks)
    confidence_lines = [f"- {factor}" for factor in confidence["factors"]]
    source_lines = _format_metadata_sources(discovery)

    return "\n".join(
        [
            "# AI MODEL SECURITY ONBOARDING ASSESSMENT",
            "",
            "## Executive Summary",
            f"Model: {model_name}",
            f"Version: {version}",
            f"Source Classification: {source_analysis['classification']}",
            f"Metadata Completeness: {completeness['percentage']}%",
            f"Assessment Confidence: {confidence['level']} ({confidence['score']}%)",
            f"Overall Onboarding Risk: {risk['overall_level']} ({risk['overall_score']})",
            f"Final Onboarding Decision: {decision['decision']}",
            "",
            decision["rationale"],
            "",
            "## Assessment Scope",
            "This assessment measures onboarding evidence risk across metadata, documentation, source trust, package contents, and file-level security indicators.",
            "It does not measure behavioral model safety, bias, prompt injection resistance, jailbreak resistance, data leakage risk, or hallucination risk.",
            "",
            "## Onboarding Risk Explanation",
            *domain_lines,
            "",
            f"Source rationale: {source_analysis['reason']}",
            "",
            "## Assessment Confidence",
            *confidence_lines,
            "",
            "## Metadata Discovery",
            *source_lines,
            "",
            "## Checklist",
            *checklist_lines,
            "",
            "## Findings Analysis",
            *finding_lines,
            "",
            "## Recommendations",
            *recommendation_lines,
            "",
            "## Final Decision",
            decision["decision"],
            "",
        ]
    )


def _format_findings(failed_checks: list[dict]) -> list[str]:
    if not failed_checks:
        return ["No open findings were identified."]

    lines = []
    for check in failed_checks:
        lines.extend(
            [
                f"### {check['category']}: {check['label']}",
                f"Finding: {check['finding']}",
                f"Impact: {check['impact']}",
                f"Evidence: {check['evidence'] or 'Not available'}",
                f"Evidence Note: {check['evidence_snippet']['note']}",
                _format_evidence_snippet(check["evidence_snippet"]),
                "",
            ]
        )
    return lines


def _format_recommendations(failed_checks: list[dict]) -> list[str]:
    if not failed_checks:
        return ["- No recommendations. Continue normal monitoring and periodic reassessment."]

    recommendations = []
    seen = set()
    for check in failed_checks:
        recommendation = check["recommendation"]
        if recommendation in seen:
            continue
        seen.add(recommendation)
        recommendations.append(f"- [{check['category']}] {recommendation}")
    return recommendations


def _format_metadata_sources(discovery: dict) -> list[str]:
    metadata_sources = discovery.get("metadata_sources", [])
    field_sources = discovery.get("field_sources", {})
    lines = []

    if metadata_sources:
        lines.append("Sources inspected: " + ", ".join(metadata_sources))
    else:
        lines.append("Sources inspected: None")

    if not field_sources:
        lines.append("No normalized metadata fields were discovered.")
        return lines

    lines.append("Normalized field evidence:")
    lines.extend(
        f"- {field}: {source}"
        for field, source in sorted(field_sources.items())
    )
    return lines


def _format_evidence_snippet(evidence_snippet: dict) -> str:
    snippet = evidence_snippet.get("snippet")
    if not snippet:
        return "Evidence Snippet: Not available"

    return "\n".join(
        [
            "Evidence Snippet:",
            "```text",
            snippet,
            "```",
        ]
    )


def save_report(report: str, output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(report, encoding="utf-8")
