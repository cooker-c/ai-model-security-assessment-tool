from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def load_rules(path: Path) -> list[dict[str, Any]]:
    return json.loads(path.read_text(encoding="utf-8"))


def _field_exists(metadata: dict, field: str) -> bool:
    value = metadata.get(field)
    if isinstance(value, str):
        return bool(value.strip())
    return value is not None


def _file_exists(scan_result: dict, filename: str) -> bool:
    return filename in scan_result.get("present_files", [])


def run_security_checks(metadata: dict, scan_result: dict, rules: list[dict[str, Any]]) -> list[dict[str, Any]]:
    checks = []

    for rule in rules:
        rule_type = rule.get("type")
        passed = False

        if rule_type == "metadata_field_required":
            passed = _field_exists(metadata, rule["field"])
        elif rule_type == "file_required":
            passed = _file_exists(scan_result, rule["filename"])
        elif rule_type == "model_artifact_required":
            passed = bool(scan_result.get("model_artifacts"))

        checks.append(
            {
                "id": rule["id"],
                "label": rule["label"],
                "passed": passed,
                "severity": rule["severity"],
                "finding": None if passed else rule["finding"],
                "recommendation": None if passed else rule["recommendation"],
            }
        )

    return checks
