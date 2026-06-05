from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from modules.analyst_notes import generate_analyst_notes
from modules.completeness import calculate_metadata_completeness
from modules.confidence_engine import calculate_assessment_confidence
from modules.decision_engine import determine_onboarding_decision
from modules.evidence_collector import attach_evidence_snippets
from modules.file_scanner import scan_model_folder
from modules.metadata_parser import parse_model_metadata
from modules.nist_mapping import build_nist_ai_rmf_mapping
from modules.report_generator import generate_markdown_report, save_report
from modules.risk_engine import calculate_risk
from modules.security_checker import load_rules, run_security_checks
from modules.source_classifier import classify_source


from modules.source_verifier import verify_source_url


def assess_model(model_folder: str | Path, *, verify_sources: bool = False) -> dict:
    folder = Path(model_folder)
    scan_result = scan_model_folder(folder)
    metadata = parse_model_metadata(folder, scan_result)
    source_analysis = classify_source(metadata)

    if verify_sources:
        url = source_analysis.get("source") or metadata.get("repository") or metadata.get("source")
        source_analysis["verification"] = verify_source_url(url)
    else:
        source_analysis["verification"] = {
            "reachable": False,
            "status": "Skipped (offline mode)",
            "http_code": None
        }

    completeness = calculate_metadata_completeness(metadata)
    confidence = calculate_assessment_confidence(metadata, completeness, source_analysis)
    rules = load_rules(Path("rules/security_rules.json"))
    checks = run_security_checks(metadata, scan_result, rules, source_analysis)
    checks = attach_evidence_snippets(checks, folder)
    risk = calculate_risk(checks)
    decision = determine_onboarding_decision(
        checks,
        risk,
        completeness,
        confidence,
        source_analysis,
    )

    assessment = {
        "folder": str(folder),
        "scan": scan_result,
        "metadata": metadata,
        "metadata_completeness": completeness,
        "source_analysis": source_analysis,
        "confidence": confidence,
        "checks": checks,
        "risk": risk,
        "decision": decision,
    }
    assessment["analyst_notes"] = generate_analyst_notes(assessment)
    assessment["nist_ai_rmf"] = build_nist_ai_rmf_mapping(assessment)
    return assessment


def _serialize_assessment(obj: object) -> object:
    """Recursively convert an assessment dict so it is JSON-serializable."""
    if isinstance(obj, dict):
        return {key: _serialize_assessment(value) for key, value in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_serialize_assessment(item) for item in obj]
    if isinstance(obj, Path):
        return str(obj)
    if isinstance(obj, set):
        return sorted(_serialize_assessment(item) for item in obj)
    if isinstance(obj, (str, int, float, bool, type(None))):
        return obj
    return str(obj)


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(description="Run a local AI model security assessment.")
    parser.add_argument("model_folder", help="Path to the local model folder to assess.")
    parser.add_argument(
        "--output",
        default="reports/generated_report.md",
        help="Where to write the Markdown assessment report.",
    )
    parser.add_argument(
        "--format",
        choices=["markdown", "json"],
        default="markdown",
        help="Output format: markdown (default) or json.",
    )
    parser.add_argument(
        "--verify-sources",
        action="store_true",
        help="Perform live HTTP verification of Hugging Face repository URLs."
    )
    args = parser.parse_args()

    assessment = assess_model(args.model_folder, verify_sources=args.verify_sources)

    if args.format == "json":
        print(json.dumps(_serialize_assessment(assessment), indent=2))
    else:
        report = generate_markdown_report(assessment)
        save_report(report, Path(args.output))
        print(report)

    decision_label = assessment.get("decision", {}).get("decision", "")
    if decision_label == "Rejected":
        sys.exit(1)
    elif decision_label == "Requires Security Review":
        sys.exit(2)
    else:
        sys.exit(0)


if __name__ == "__main__":
    main()
