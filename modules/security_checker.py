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


def _model_card_available(metadata: dict, scan_result: dict) -> bool:
    documentation = metadata.get("documentation", {})
    return bool(documentation.get("model_card_available")) or _file_exists(scan_result, "model_card.md")


def _documentation_has_keywords(metadata: dict, keywords: list[str]) -> bool:
    documentation = metadata.get("documentation", {})
    lowered_keywords = {keyword.lower() for keyword in keywords}

    if lowered_keywords & {"description", "overview", "summary"}:
        return bool(documentation.get("description_present"))
    if lowered_keywords & {"limitation", "limitations", "known issues", "out of scope", "not intended", "supports only", "does not", "requirements"}:
        return bool(documentation.get("limitations_present"))
    if lowered_keywords & {"training", "fine-tuning", "provider", "huggingface.co", "github.com", "artifact registry", "lineage"}:
        return bool(documentation.get("provenance_present") or metadata.get("provenance") or metadata.get("source_model"))

    return False


def _matching_files(scan_result: dict, extensions: list[str]) -> list[dict[str, Any]]:
    extension_set = {extension.lower() for extension in extensions}
    return [
        file for file in scan_result.get("files", [])
        if file.get("extension") in extension_set
    ]


def _has_model_artifact_or_manifest(scan_result: dict) -> bool:
    return bool(scan_result.get("model_artifacts") or scan_result.get("model_artifact_manifests"))


def _model_artifact_evidence(scan_result: dict) -> str | None:
    artifact_names = [file["name"] for file in scan_result.get("model_artifacts", [])]
    manifest_names = [file["name"] for file in scan_result.get("model_artifact_manifests", [])]
    names = artifact_names + manifest_names
    return ", ".join(names) if names else None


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
            discovery = metadata.get("discovery", {})
            field_source = discovery.get("field_sources", {}).get(rule["field"])
            field_confidence = discovery.get("field_confidence", {}).get(rule["field"])
            evidence = f"metadata.{rule['field']}"
            if field_source:
                evidence += f" from {field_source}"
            if field_confidence:
                evidence += f" ({field_confidence} confidence)"
        elif rule_type == "file_required":
            passed = _file_exists(scan_result, rule["filename"])
            evidence = rule["filename"]
        elif rule_type == "model_card_required":
            passed = _model_card_available(metadata, scan_result)
            evidence = "model_card.md or README.md Hugging Face model card"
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
            passed = source_analysis.get("classification") in {"Trusted", "Internal", "Community"}
            evidence = source_analysis.get("reason")
        elif rule_type == "model_artifact_required":
            passed = _has_model_artifact_or_manifest(scan_result)
            evidence = _model_artifact_evidence(scan_result)
        elif rule_type == "forbidden_extension":
            matched_files = _matching_files(scan_result, rule.get("extensions", []))
            if matched_files:
                for file in matched_files:
                    checks.append(_build_check(rule, "FAIL", evidence=file.get("relative_path", file["name"])))
                continue
            passed = True
            evidence = ", ".join(rule.get("extensions", []))
        elif rule_type == "checksum_verification":
            checksum_file = scan_result.get("checksum_file_found")
            if checksum_file:
                mismatches = scan_result.get("checksum_mismatches", [])
                if mismatches:
                    passed = False
                    evidence = f"Mismatched files in {checksum_file}: " + ", ".join(mismatches)
                else:
                    passed = True
                    evidence = f"All files verified against {checksum_file}"
            else:
                passed = True
                evidence = "No checksum file found in model package"

        checks.append(_build_check(rule, "PASS" if passed else "FAIL", evidence=evidence))

    return checks
