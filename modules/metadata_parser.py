from __future__ import annotations

import json
import re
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

LICENSE_FILENAMES = ("LICENSE", "LICENSE.txt", "LICENSE.md", "COPYING")
HF_REPOSITORY_PATTERN = re.compile(
    r"https?://huggingface\.co/([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)",
    re.IGNORECASE,
)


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


def _parse_yaml_front_matter(text: str) -> dict[str, str]:
    if not text.startswith("---"):
        return {}

    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}

    front_matter: dict[str, str] = {}
    for line in lines[1:]:
        if line.strip() == "---":
            return front_matter
        if ":" not in line or line.lstrip().startswith("#"):
            continue
        key, value = line.split(":", 1)
        cleaned_value = value.strip().strip("'\"")
        if cleaned_value:
            front_matter[key.strip()] = cleaned_value

    return {}


def _contains_any(text: str, keywords: list[str]) -> bool:
    lowered = text.lower()
    return any(keyword.lower() in lowered for keyword in keywords)


def _discover_license_file(folder: Path) -> str | None:
    for filename in LICENSE_FILENAMES:
        if (folder / filename).exists():
            return filename
    return None


def _extract_first_heading(markdown: str) -> str | None:
    for line in markdown.splitlines():
        stripped = line.strip()
        if stripped.startswith("# "):
            heading = stripped.lstrip("#").strip()
            if heading:
                return heading
    return None


def _extract_hf_repository(text: str) -> str | None:
    match = HF_REPOSITORY_PATTERN.search(text)
    if not match:
        return None
    return f"https://huggingface.co/{match.group(1)}"


def _repository_slug(repository: str | None) -> str | None:
    if not repository:
        return None
    match = HF_REPOSITORY_PATTERN.search(repository)
    if match:
        return match.group(1)
    return None


def _set_if_missing(parsed: dict, sources: dict, field: str, value: Any, source: str) -> None:
    if not value:
        return
    if isinstance(value, str):
        value = value.strip()
        if not value:
            return
    if not parsed.get(field):
        parsed[field] = value
        sources[field] = source


def _has_hf_model_card_structure(readme_text: str, front_matter: dict[str, str]) -> bool:
    if not readme_text.strip():
        return False

    hf_yaml_keys = {"license", "library_name", "pipeline_tag", "tags", "datasets", "base_model"}
    has_hf_yaml = any(key in front_matter for key in hf_yaml_keys)
    has_model_card_sections = _contains_any(
        readme_text,
        ["model overview", "model description", "intended use", "limitations", "quickstart", "license"],
    )
    return has_hf_yaml or has_model_card_sections


def parse_model_metadata(folder: Path, scan_result: dict) -> dict:
    config = _read_json(folder / "config.json")
    model_index = _read_json(folder / "model_index.json")
    metadata_file = _read_json(folder / "metadata.json")
    merged = {**config, **model_index, **metadata_file}

    readme_text = _read_markdown(folder, "README.md")
    model_card_text = _read_markdown(folder, "model_card.md")
    combined_docs = f"{readme_text}\n{model_card_text}".strip()
    readme_yaml = _parse_yaml_front_matter(readme_text)
    license_file = _discover_license_file(folder)
    field_sources: dict[str, str] = {}

    parsed = {}
    for field, aliases in FIELD_ALIASES.items():
        value = _first_value(metadata_file, aliases)
        source = "metadata.json"
        if value is None:
            value = _first_value(model_index, aliases)
            source = "model_index.json"
        if value is None:
            value = _first_value(config, aliases)
            source = "config.json"
        if value is not None:
            parsed[field] = value
            field_sources[field] = source
        else:
            parsed[field] = None

    readme_heading = _extract_first_heading(readme_text)
    hf_repository = _extract_hf_repository(combined_docs)
    if not hf_repository and readme_yaml.get("license_link"):
        hf_repository = _extract_hf_repository(readme_yaml["license_link"])
    repository_slug = _repository_slug(hf_repository)

    _set_if_missing(parsed, field_sources, "license", readme_yaml.get("license"), "README.md YAML front matter")
    _set_if_missing(parsed, field_sources, "license", license_file, "license file")
    _set_if_missing(parsed, field_sources, "repository", hf_repository, "README.md")
    _set_if_missing(parsed, field_sources, "source", hf_repository or readme_yaml.get("source"), "README.md")
    _set_if_missing(parsed, field_sources, "model_name", readme_heading, "README.md heading")
    if repository_slug:
        owner, repo_name = repository_slug.split("/", 1)
        _set_if_missing(parsed, field_sources, "owner", owner, "Hugging Face repository namespace")
        _set_if_missing(parsed, field_sources, "model_name", repo_name, "Hugging Face repository slug")
        _set_if_missing(parsed, field_sources, "version", repo_name, "Hugging Face release identifier")

    if not parsed.get("description") and readme_text.strip():
        description = readme_heading or readme_text.strip().splitlines()[0].lstrip("# ").strip()
        _set_if_missing(parsed, field_sources, "description", description, "README.md")

    if not parsed.get("repository"):
        repository = parsed.get("source") if _looks_like_repository(parsed.get("source")) else None
        _set_if_missing(parsed, field_sources, "repository", repository, "source field")

    model_card_from_readme = _has_hf_model_card_structure(readme_text, readme_yaml)
    parsed["documentation"] = {
        "readme_present": "README.md" in scan_result["present_files"],
        "model_card_present": "model_card.md" in scan_result["present_files"],
        "readme_is_model_card": model_card_from_readme,
        "model_card_available": "model_card.md" in scan_result["present_files"] or model_card_from_readme,
        "readme_excerpt": readme_text[:1000],
        "model_card_excerpt": model_card_text[:1000],
        "combined_text": combined_docs[:3000],
        "readme_yaml": readme_yaml,
        "license_file": license_file,
        "description_present": bool(parsed.get("description"))
        or _contains_any(combined_docs, ["description", "overview", "summary"]),
        "limitations_present": bool(parsed.get("limitations"))
        or _contains_any(combined_docs, ["limitation", "limitations", "known issues", "out of scope", "not intended"]),
    }
    parsed["discovery"] = {
        "metadata_sources": [
            source for source, present in {
                "README.md": bool(readme_text),
                "README.md YAML front matter": bool(readme_yaml),
                "LICENSE": bool(license_file),
                "metadata.json": bool(metadata_file),
                "model_index.json": bool(model_index),
                "config.json": bool(config),
            }.items()
            if present
        ],
        "field_sources": field_sources,
    }
    parsed["raw"] = {"config": config, "model_index": model_index, "metadata": metadata_file}
    return parsed


def _looks_like_repository(value: Any) -> bool:
    if not isinstance(value, str):
        return False
    lowered = value.lower()
    return "github.com" in lowered or "huggingface.co" in lowered or "/" in lowered
