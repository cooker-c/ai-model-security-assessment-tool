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
    model_type = metadata.get("detected_model_type") or "Unknown"
    model_type_confidence = metadata.get("model_type_confidence") or "Low"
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
    completeness_lines = _format_completeness(completeness)
    model_type_lines = _format_model_type(metadata)
    source_lines = _format_metadata_sources(metadata)

    return "\n".join(
        [
            "# AI MODEL SECURITY ONBOARDING ASSESSMENT",
            "",
            "## Executive Summary",
            f"Model: {model_name}",
            f"Model Type: {model_type}",
            f"Model Type Confidence: {model_type_confidence}",
            f"Version: {version}",
            f"Publisher Reputation: {source_analysis['classification']}",
            f"Metadata Completeness Overall: {completeness['percentage']}%",
            f"Assessment Confidence: {confidence['level']} ({confidence['score']}%)",
            f"Overall Onboarding Risk: {risk['overall_level']} ({risk['overall_score']})",
            f"Final Onboarding Decision: {decision['decision']}",
            "",
            decision["rationale"],
            "",
            "## Assessment Scope",
            "Evaluated:",
            "✓ Governance",
            "✓ Documentation",
            "✓ Supply Chain",
            "✓ Security Artifacts",
            "",
            "Not Evaluated:",
            "✗ Model Safety",
            "✗ Hallucination Risk",
            "✗ Prompt Injection Resistance",
            "✗ Bias",
            "✗ Jailbreak Resistance",
            "✗ Data Leakage Risk",
            "",
            "## Onboarding Risk Explanation",
            *domain_lines,
            "",
            f"Publisher: {source_analysis.get('publisher') or 'Unknown'}",
            f"Publisher reputation: {source_analysis['classification']}",
            f"Source rationale: {source_analysis['reason']}",
            "",
            "## Model Type Detection",
            *model_type_lines,
            "",
            "## Metadata Completeness",
            *completeness_lines,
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


def _format_model_type(metadata: dict) -> list[str]:
    evidence = metadata.get("model_type_evidence", [])
    lines = [
        f"Detected Type: {metadata.get('detected_model_type') or 'Unknown'}",
        f"Confidence: {metadata.get('model_type_confidence') or 'Low'}",
        "Evidence:",
    ]
    lines.extend(f"- {item}" for item in evidence)
    return lines


def _format_completeness(completeness: dict) -> list[str]:
    tiers = completeness.get("tiers", {})
    if not tiers:
        return [f"Overall: {completeness.get('percentage', 0)}%"]

    lines = []
    for tier_name in ["required", "optional", "advanced"]:
        tier = tiers.get(tier_name)
        if not tier:
            continue
        lines.append(
            f"{tier['label']}: {tier['percentage']}% "
            f"({tier['complete_fields']}/{tier['total_fields']})"
        )
    lines.append(f"Overall: {completeness.get('percentage', 0)}%")
    return lines


def _format_metadata_sources(metadata: dict) -> list[str]:
    discovery = metadata.get("discovery", {})
    metadata_sources = discovery.get("metadata_sources", [])
    field_sources = discovery.get("field_sources", {})
    field_confidence = discovery.get("field_confidence", {})
    field_evidence = discovery.get("field_evidence", {})
    lines = []

    if metadata_sources:
        lines.append("Sources inspected: " + ", ".join(metadata_sources))
    else:
        lines.append("Sources inspected: None")

    if not field_sources:
        lines.append("No normalized metadata fields were discovered.")
        return lines

    lines.append("Normalized field evidence:")
    for field, source in sorted(field_sources.items()):
        value = metadata.get(field)
        if isinstance(value, list):
            value = ", ".join(str(item) for item in value)
        lines.extend(
            [
                f"{_display_field_name(field)}:",
                f"- Value: {value}",
                f"- Confidence: {field_confidence.get(field, 'Low')}",
                f"- Source: {source}",
                f"- Evidence: {field_evidence.get(field, 'Not available')}",
            ]
        )
    return lines


def _display_field_name(field: str) -> str:
    return field.replace("_", " ").title()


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
