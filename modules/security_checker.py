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


def _documentation_has_keywords(metadata: dict, keywords: list[str]) -> bool:
    documentation = metadata.get("documentation", {})
    combined_text = documentation.get("combined_text", "")
    lowered = combined_text.lower()
    return any(keyword.lower() in lowered for keyword in keywords)


def _matching_files(scan_result: dict, extensions: list[str]) -> list[dict[str, Any]]:
    extension_set = {extension.lower() for extension in extensions}
    return [
        file for file in scan_result.get("files", [])
        if file.get("extension") in extension_set
    ]


def _build_check(rule: dict[str, Any], status: str, evidence: str | None = None) -> dict[str, Any]:
    return {
        "id": rule["id"],
        "category": rule["category"],
        "label": rule["label"],
        "rule_type": rule.get("type"),
        "field": rule.get("field"),
        "filename": rule.get("filename"),
        "extensions": rule.get("extensions", []),
        "keywords": rule.get("keywords", []),
        "status": status,
        "passed": status == "PASS",
        "severity": rule["severity"].upper(),
        "finding": None if status == "PASS" else rule["finding"],
        "impact": None if status == "PASS" else rule["impact"],
        "recommendation": None if status == "PASS" else rule["recommendation"],
        "evidence": evidence,
    }


def run_security_checks(
    metadata: dict,
    scan_result: dict,
    rules: list[dict[str, Any]],
    source_analysis: dict | None = None,
) -> list[dict[str, Any]]:
    checks = []
    source_analysis = source_analysis or {}

    for rule in rules:
        rule_type = rule.get("type")
        passed = False
        evidence = None

        if rule_type == "metadata_field_required":
            passed = _field_exists(metadata, rule["field"])
            evidence = f"metadata.{rule['field']}"
        elif rule_type == "file_required":
            passed = _file_exists(scan_result, rule["filename"])
            evidence = rule["filename"]
        elif rule_type == "metadata_or_documentation_required":
            passed = _field_exists(metadata, rule["field"]) or _documentation_has_keywords(
                metadata,
                rule.get("keywords", []),
            )
            evidence = f"metadata.{rule['field']} or documentation keywords"
        elif rule_type == "documentation_keyword_required":
            passed = _documentation_has_keywords(metadata, rule.get("keywords", []))
            evidence = "README.md/model_card.md"
        elif rule_type == "source_trust_required":
            passed = source_analysis.get("classification") == "Trusted"
            evidence = source_analysis.get("reason")
        elif rule_type == "model_artifact_required":
            passed = bool(scan_result.get("model_artifacts"))
            evidence = ", ".join(file["name"] for file in scan_result.get("model_artifacts", [])) or None
        elif rule_type == "forbidden_extension":
            matched_files = _matching_files(scan_result, rule.get("extensions", []))
            if matched_files:
                for file in matched_files:
                    checks.append(_build_check(rule, "FAIL", evidence=file["name"]))
                continue
            passed = True
            evidence = ", ".join(rule.get("extensions", []))

        checks.append(_build_check(rule, "PASS" if passed else "FAIL", evidence=evidence))

    return checks
