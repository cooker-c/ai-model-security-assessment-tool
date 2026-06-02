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
    "intended_use": ["intended_use", "use_case", "task"],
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


def parse_model_metadata(folder: Path, scan_result: dict) -> dict:
    config = _read_json(folder / "config.json")
    metadata_file = _read_json(folder / "metadata.json")
    merged = {**config, **metadata_file}

    parsed = {field: _first_value(merged, aliases) for field, aliases in FIELD_ALIASES.items()}
    parsed["documentation"] = {
        "readme_present": "README.md" in scan_result["present_files"],
        "model_card_present": "model_card.md" in scan_result["present_files"],
        "readme_excerpt": _read_markdown(folder, "README.md")[:1000],
        "model_card_excerpt": _read_markdown(folder, "model_card.md")[:1000],
    }
    parsed["raw"] = {"config": config, "metadata": metadata_file}
    return parsed
