from __future__ import annotations

from pathlib import Path
from typing import Any


TEXT_EXTENSIONS = {".json", ".md", ".txt", ".yaml", ".yml", ".py", ".sh", ".ps1", ".bat"}
METADATA_FILES = ("metadata.json", "model_index.json", "config.json", "README.md")
LICENSE_FILES = ("LICENSE", "LICENSE.txt", "LICENSE.md", "COPYING")


def attach_evidence_snippets(checks: list[dict[str, Any]], model_folder: Path) -> list[dict[str, Any]]:
    return [
        {
            **check,
            "evidence_snippet": _evidence_for_check(check, model_folder),
        }
        for check in checks
    ]


def _evidence_for_check(check: dict[str, Any], model_folder: Path) -> dict[str, str | None]:
    if check["status"] == "PASS":
        return {"file": None, "snippet": None, "note": "Rule passed."}

    rule_type = check.get("rule_type")

    if rule_type == "metadata_field_required":
        return _metadata_evidence(model_folder, check.get("field"))

    if rule_type == "metadata_or_documentation_required":
        return _documentation_evidence(model_folder, check.get("keywords", []))

    if rule_type == "model_card_required":
        return _documentation_evidence(model_folder, ["model card", "license", "pipeline_tag", "model overview"])

    if rule_type == "documentation_keyword_required":
        return _documentation_evidence(model_folder, check.get("keywords", []))

    if rule_type == "source_trust_required":
        return _source_evidence(model_folder)

    if rule_type == "file_required":
        return {
            "file": check.get("filename"),
            "snippet": None,
            "note": "Required file was not found in the model folder.",
        }

    if rule_type == "model_artifact_required":
        return {
            "file": None,
            "snippet": None,
            "note": "No supported model artifact extension was detected.",
        }

    if rule_type == "forbidden_extension":
        return _file_detection_evidence(model_folder, check.get("evidence"))

    return {"file": None, "snippet": None, "note": "No evidence snippet available for this rule type."}


def _metadata_evidence(model_folder: Path, field: str | None) -> dict[str, str | None]:
    snippets = []
    files = []
    for filename in METADATA_FILES:
        path = model_folder / filename
        if not path.exists():
            continue
        files.append(filename)
        snippets.append(_read_text_snippet(path))

    note = f"Field '{field}' was not found in inspected metadata or model card sources." if field else "Metadata field was not found."
    return {
        "file": ", ".join(files) if files else None,
        "snippet": "\n\n".join(snippets) if snippets else None,
        "note": note,
    }


def _documentation_evidence(model_folder: Path, keywords: list[str]) -> dict[str, str | None]:
    documentation_files = [model_folder / "README.md", model_folder / "model_card.md"]
    snippets = []
    files = []

    for path in documentation_files:
        if not path.exists():
            continue
        files.append(path.name)
        snippets.append(_read_text_snippet(path))

    keyword_text = ", ".join(keywords) if keywords else "required documentation terms"
    return {
        "file": ", ".join(files) if files else None,
        "snippet": "\n\n".join(snippets) if snippets else None,
        "note": f"Expected evidence was not found for: {keyword_text}.",
    }


def _source_evidence(model_folder: Path) -> dict[str, str | None]:
    source_terms = ["source", "repository", "repo_url", "origin", "provider", "huggingface.co", "github.com"]
    matches = []
    files = []

    for filename in (*METADATA_FILES, *LICENSE_FILES):
        path = model_folder / filename
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        lines = text.splitlines()
        relevant = [
            f"{line_number}: {line}"
            for line_number, line in enumerate(lines, start=1)
            if any(term in line.lower() for term in source_terms)
        ]
        if relevant:
            files.append(filename)
            matches.append(f"# {filename}\n" + "\n".join(relevant))

    return {
        "file": ", ".join(files) if files else None,
        "snippet": "\n\n".join(matches) if matches else None,
        "note": "Source was documented but did not match a locally trusted source pattern.",
    }


def _file_detection_evidence(model_folder: Path, filename: str | None) -> dict[str, str | None]:
    if not filename:
        return {"file": None, "snippet": None, "note": "Flagged file evidence was not available."}

    path = model_folder / filename
    if path.exists() and path.suffix.lower() in TEXT_EXTENSIONS:
        return {
            "file": filename,
            "snippet": _read_text_snippet(path),
            "note": "Flagged file was detected in the model package.",
        }

    return {
        "file": filename,
        "snippet": None,
        "note": "Flagged file was detected in the model package. Snippet omitted because it is binary or unsupported text.",
    }


def _read_text_snippet(path: Path, max_lines: int = 40, max_chars: int = 1600) -> str:
    text = path.read_text(encoding="utf-8", errors="ignore")
    numbered_lines = [
        f"{line_number}: {line}"
        for line_number, line in enumerate(text.splitlines(), start=1)
    ]
    snippet = "\n".join(numbered_lines[:max_lines])
    if len(snippet) > max_chars:
        snippet = snippet[:max_chars].rstrip() + "\n..."
    return f"# {path.name}\n{snippet}"
