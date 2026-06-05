from __future__ import annotations


def generate_analyst_notes(assessment: dict) -> list[str]:
    metadata = assessment["metadata"]
    checks = assessment["checks"]
    source = assessment["source_analysis"]
    completeness = assessment["metadata_completeness"]
    governance_readiness = completeness.get("governance_readiness", {})
    failed = [check for check in checks if check["status"] == "FAIL"]
    passed = [check for check in checks if check["status"] == "PASS"]

    notes = []
    positive_signals = []
    if metadata.get("version"):
        positive_signals.append("version information")
    if metadata.get("documentation", {}).get("readme_present"):
        positive_signals.append("README documentation")
    if metadata.get("documentation", {}).get("model_card_available"):
        positive_signals.append("model card evidence")
    if metadata.get("provenance_details", {}).get("provenance") == "documented":
        positive_signals.append("provenance evidence")

    if positive_signals:
        notes.append(f"The model includes {', '.join(positive_signals)}.")
    else:
        notes.append("The model package provides limited onboarding evidence.")

    if failed:
        high_or_critical = [
            check for check in failed
            if check.get("severity") in {"HIGH", "CRITICAL"}
        ]
        if high_or_critical:
            labels = ", ".join(check["label"].lower() for check in high_or_critical[:3])
            notes.append(f"However, high-priority gaps remain around {labels}.")
        else:
            notes.append("Remaining findings appear to be documentation or governance quality gaps.")
    else:
        notes.append("No open onboarding findings were identified by the current local ruleset.")

    source_class = source.get("classification", "Unknown")
    source_confidence = source.get("source_confidence", "Low")
    notes.append(f"Source classification is {source_class} with {source_confidence} confidence.")

    if governance_readiness.get("level") in {"Poor", "Fair"}:
        missing = ", ".join(governance_readiness.get("critical_missing", [])) or "critical governance fields"
        notes.append(
            f"Although metadata completeness is {completeness.get('percentage', 0)}%, governance readiness is {governance_readiness['level']} because {missing} are missing."
        )

    conflicts = metadata.get("discovery", {}).get("conflicts", [])
    for conflict in conflicts[:3]:
        notes.append(
            f"Metadata conflict detected: {conflict['field']} has different values across sources ({conflict['winning_source']} vs {conflict['conflicting_source']})."
        )

    if failed:
        notes.append("Before onboarding, the open findings should be resolved or formally accepted by the responsible review owner.")
    else:
        notes.append("The model can proceed through normal onboarding controls and periodic reassessment.")

    return notes
