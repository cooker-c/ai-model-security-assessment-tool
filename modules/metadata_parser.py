from __future__ import annotations

import json
from pathlib import Path
from typing import Any


FIELD_ALIASES = {
    "model_name": ["model_name", "name", "model"],
    "version": ["version", "model_version"],
    "source": ["source", "origin", "repository", "repo_url"],
    "owner": ["owner", "publisher", "provider", "organization"],
    "license": ["license", "license_name", "license_type"],
    "description": ["description", "summary", "model_description"],
    "intended_use": ["intended_use", "use_case", "task"],
    "repository": ["repository", "repo_url", "repository_url", "source_url", "model_url"],
    "provenance": ["provenance", "lineage", "artifact_registry", "training_lineage"],
    "limitations": ["limitations", "known_limitations", "constraints"],
}


def _read_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}

    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {"_parse_error": f"Invalid JSON in {path.name}"}


def _first_value(data: dict[str, Any], aliases: list[str]) -> Any:
    for key in aliases:
        if key in data and data[key]:
            return data[key]
    return None


def _read_markdown(folder: Path, filename: str) -> str:
    path = folder / filename
    if not path.exists():
        return ""
    return path.read_text(encoding="utf-8", errors="ignore")


def _contains_any(text: str, keywords: list[str]) -> bool:
    lowered = text.lower()
    return any(keyword.lower() in lowered for keyword in keywords)


def parse_model_metadata(folder: Path, scan_result: dict) -> dict:
    config = _read_json(folder / "config.json")
    metadata_file = _read_json(folder / "metadata.json")
    merged = {**config, **metadata_file}

    parsed = {field: _first_value(merged, aliases) for field, aliases in FIELD_ALIASES.items()}
    readme_text = _read_markdown(folder, "README.md")
    model_card_text = _read_markdown(folder, "model_card.md")
    combined_docs = f"{readme_text}\n{model_card_text}".strip()

    if not parsed.get("description") and readme_text.strip():
        parsed["description"] = readme_text.strip().splitlines()[0].lstrip("# ").strip()

    if not parsed.get("repository"):
        parsed["repository"] = parsed.get("source") if _looks_like_repository(parsed.get("source")) else None

    parsed["documentation"] = {
        "readme_present": "README.md" in scan_result["present_files"],
        "model_card_present": "model_card.md" in scan_result["present_files"],
        "readme_excerpt": readme_text[:1000],
        "model_card_excerpt": model_card_text[:1000],
        "combined_text": combined_docs[:3000],
        "description_present": bool(parsed.get("description"))
        or _contains_any(combined_docs, ["description", "overview", "summary"]),
        "limitations_present": bool(parsed.get("limitations"))
        or _contains_any(combined_docs, ["limitation", "limitations", "known issues", "out of scope", "not intended"]),
    }
    parsed["raw"] = {"config": config, "metadata": metadata_file}
    return parsed


def _looks_like_repository(value: Any) -> bool:
    if not isinstance(value, str):
        return False
    lowered = value.lower()
    return "github.com" in lowered or "huggingface.co" in lowered or "/" in lowered
