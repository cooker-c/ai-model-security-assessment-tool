from __future__ import annotations

import argparse
from pathlib import Path

from modules.file_scanner import scan_model_folder
from modules.metadata_parser import parse_model_metadata
from modules.report_generator import generate_markdown_report, save_report
from modules.risk_engine import calculate_risk
from modules.security_checker import load_rules, run_security_checks


def assess_model(model_folder: str | Path) -> dict:
    folder = Path(model_folder)
    scan_result = scan_model_folder(folder)
    metadata = parse_model_metadata(folder, scan_result)
    rules = load_rules(Path("rules/security_rules.json"))
    checks = run_security_checks(metadata, scan_result, rules)
    risk = calculate_risk(checks)

    return {
        "folder": str(folder),
        "scan": scan_result,
        "metadata": metadata,
        "checks": checks,
        "risk": risk,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Run a local AI model security assessment.")
    parser.add_argument("model_folder", help="Path to the local model folder to assess.")
    parser.add_argument(
        "--output",
        default="reports/generated_report.md",
        help="Where to write the Markdown assessment report.",
    )
    args = parser.parse_args()

    assessment = assess_model(args.model_folder)
    report = generate_markdown_report(assessment)
    save_report(report, Path(args.output))
    print(report)


if __name__ == "__main__":
    main()
