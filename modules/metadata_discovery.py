from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import yaml


FIELD_ALIASES = {
    "model_name": ["model_name", "name", "model"],
    "version": ["version", "model_version"],
    "model_type": ["model_type", "type", "pipeline_tag"],
    "architecture": ["architecture", "architectures"],
    "source": ["source", "origin", "repository", "repo_url"],
    "owner": ["owner", "publisher", "provider", "organization"],
    "license": ["license", "license_name", "license_type"],
    "description": ["description", "summary", "model_description"],
    "intended_use": ["intended_use", "use_case", "task"],
    "repository": ["repository", "repo_url", "repository_url", "source_url", "model_url"],
    "provenance": ["provenance", "lineage", "artifact_registry", "training_lineage"],
    "limitations": ["limitations", "known_limitations", "constraints"],
    "source_model": ["source_model", "base_model", "upstream_model", "base_model_name_or_path", "finetuned_from"],
    "provider": ["provider", "base_model_provider", "source_provider"],
    "contact": ["contact", "maintainer_email", "email", "maintainer", "contact_info", "author_email"],
    "data_sources": ["data_sources", "datasets", "training_data", "dataset", "data", "training_datasets"],
    "evaluation_results": ["evaluation_results", "metrics", "eval_results", "evaluation", "eval", "results", "benchmark_results"],
    "deployment_environment": ["deployment_environment", "environment", "deployment", "target_environment", "runtime_environment"],
    "bias_assessment": ["bias_assessment", "bias", "fairness", "bias_analysis", "ethical_considerations"],
}

OWNER_ALIASES = [
    "developed by",
    "author",
    "creator",
    "created by",
    "maintainer",
    "maintained by",
    "publisher",
    "published by",
    "organization",
    "team",
    "fine-tuned by",
    "trained by",
    "built by",
]

SOURCE_ALIASES = [
    "base model",
    "finetuned from",
    "fine-tuned from",
    "fine tuned from",
    "finetuned from model",
    "fine-tuned from model",
    "derived from",
    "based on",
    "upstream",
    "provider",
    "lineage",
    "source model",
]

LICENSE_FILENAMES = ("LICENSE", "LICENSE.txt", "LICENSE.md", "COPYING")
HF_REPOSITORY_PATTERN = re.compile(
    r"https?://huggingface\.co/([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)",
    re.IGNORECASE,
)
HF_DATASET_PATTERN = re.compile(
    r"https?://huggingface\.co/datasets/",
    re.IGNORECASE,
)

# Namespaces on Hugging Face that are NOT model publishers.
_HF_NON_MODEL_NAMESPACES = {"datasets", "spaces", "docs", "blog", "papers"}

FIELD_SOURCE_CONFIDENCE = {
    "metadata.json": "High",
    "model_index.json": "High",
    "config.json": "High",
    "adapter_config.json": "High",
    "README.md YAML front matter": "High",
    "license file": "High",
    "Repository Namespace": "High",
    "README Pattern": "Medium",
    "Markdown Documentation": "Medium",
    "README.md": "Medium",
    "README.md heading": "Medium",
    "Hugging Face repository slug": "Medium",
    "Hugging Face release identifier": "Medium",
    "source field": "Medium",
}


def discover_model_metadata(folder: Path, scan_result: dict) -> dict:
    config = _read_json(folder / "config.json")
    adapter_config = _read_json(folder / "adapter_config.json")
    model_index = _read_json(folder / "model_index.json")
    metadata_file = _read_json(folder / "metadata.json")

    readme_text = _read_markdown(folder, "README.md")
    model_card_text = _read_markdown(folder, "model_card.md")
    combined_docs = f"{readme_text}\n{model_card_text}".strip()
    readme_yaml = _parse_yaml_front_matter(readme_text)
    license_file = _discover_license_file(folder)

    parsed: dict[str, Any] = {}
    field_sources: dict[str, str] = {}
    field_evidence: dict[str, str] = {}
    candidates: dict[str, list[dict[str, Any]]] = {}

    for field, aliases in FIELD_ALIASES.items():
        value, source = _first_structured_value(metadata_file, aliases, "metadata.json")
        if value is None:
            value, source = _first_structured_value(model_index, aliases, "model_index.json")
        if value is None:
            value, source = _first_structured_value(config, aliases, "config.json")
        if value is None:
            value, source = _first_structured_value(adapter_config, aliases, "adapter_config.json")
        if value is not None:
            # If config/adapter stores a "model_name" that looks like a base-model
            # reference (org/model) rather than a display name, demote it so the
            # README heading can win later.
            if field == "model_name" and isinstance(value, str) and "/" in value:
                _track_candidate(candidates, field, value, source, f"{source}.{field}")
            else:
                _set_if_missing(parsed, field_sources, field_evidence, field, value, source, f"{source}.{field}")
                _track_candidate(candidates, field, value, source, f"{source}.{field}")
        else:
            parsed[field] = None

    readme_heading = _extract_first_heading(readme_text)
    hf_repository = _extract_hf_repository(combined_docs)
    if not hf_repository and readme_yaml.get("license_link"):
        hf_repository = _extract_hf_repository(readme_yaml["license_link"])
    repository_slug = _repository_slug(hf_repository)

    _set_if_missing(parsed, field_sources, field_evidence, "license", readme_yaml.get("license"), "README.md YAML front matter", "README.md YAML front matter: license")
    _track_candidate(candidates, "license", readme_yaml.get("license"), "README.md YAML front matter", "README.md YAML front matter: license")
    _set_if_missing(parsed, field_sources, field_evidence, "license", license_file, "license file", license_file)
    _track_candidate(candidates, "license", license_file, "license file", license_file)
    _set_if_missing(parsed, field_sources, field_evidence, "source_model", readme_yaml.get("base_model"), "README.md YAML front matter", "README.md YAML front matter: base_model")
    _track_candidate(candidates, "source_model", readme_yaml.get("base_model"), "README.md YAML front matter", "README.md YAML front matter: base_model")
    _set_if_missing(parsed, field_sources, field_evidence, "provenance", readme_yaml.get("base_model"), "README.md YAML front matter", "README.md YAML front matter: base_model")
    _track_candidate(candidates, "provenance", readme_yaml.get("base_model"), "README.md YAML front matter", "README.md YAML front matter: base_model")

    # Extract new fields from YAML front matter if present
    for yaml_field, metadata_field in [
        ("contact", "contact"), ("email", "contact"), ("maintainer", "contact"),
        ("datasets", "data_sources"), ("data_sources", "data_sources"),
        ("metrics", "evaluation_results"), ("evaluation_results", "evaluation_results"),
        ("environment", "deployment_environment"), ("deployment_environment", "deployment_environment"),
        ("bias", "bias_assessment"), ("bias_assessment", "bias_assessment")
    ]:
        if readme_yaml.get(yaml_field):
            _set_if_missing(parsed, field_sources, field_evidence, metadata_field, readme_yaml[yaml_field], "README.md YAML front matter", f"README.md YAML front matter: {yaml_field}")
            _track_candidate(candidates, metadata_field, readme_yaml[yaml_field], "README.md YAML front matter", f"README.md YAML front matter: {yaml_field}")
    _set_if_missing(parsed, field_sources, field_evidence, "repository", hf_repository, "README.md", "Hugging Face URL in documentation")
    _track_candidate(candidates, "repository", hf_repository, "README.md", "Hugging Face URL in documentation")
    _set_if_missing(parsed, field_sources, field_evidence, "source", hf_repository or readme_yaml.get("source"), "README.md", "Source URL in documentation")
    _track_candidate(candidates, "source", hf_repository or readme_yaml.get("source"), "README.md", "Source URL in documentation")
    _set_if_missing(parsed, field_sources, field_evidence, "model_name", readme_heading, "README.md heading", "First README heading")
    _track_candidate(candidates, "model_name", readme_heading, "README.md heading", "First README heading")

    if repository_slug:
        owner, repo_name = repository_slug.split("/", 1)
        _set_if_missing(parsed, field_sources, field_evidence, "owner", owner, "Repository Namespace", f"Hugging Face namespace: {owner}")
        _track_candidate(candidates, "owner", owner, "Repository Namespace", f"Hugging Face namespace: {owner}")
        _set_if_missing(parsed, field_sources, field_evidence, "model_name", repo_name, "Hugging Face repository slug", f"Hugging Face repo slug: {repository_slug}")
        _track_candidate(candidates, "model_name", repo_name, "Hugging Face repository slug", f"Hugging Face repo slug: {repository_slug}")
        _set_if_missing(parsed, field_sources, field_evidence, "version", repo_name, "Hugging Face release identifier", f"Hugging Face repo name: {repo_name}")
        _track_candidate(candidates, "version", repo_name, "Hugging Face release identifier", f"Hugging Face repo name: {repo_name}")

    auto_mapping = adapter_config.get("auto_mapping", {})
    if isinstance(auto_mapping, dict):
        _set_if_missing(parsed, field_sources, field_evidence, "architecture", auto_mapping.get("base_model_class"), "adapter_config.json", "adapter_config.json.auto_mapping.base_model_class")
        _track_candidate(candidates, "architecture", auto_mapping.get("base_model_class"), "adapter_config.json", "adapter_config.json.auto_mapping.base_model_class")
    _set_if_missing(parsed, field_sources, field_evidence, "model_type", adapter_config.get("task_type"), "adapter_config.json", "adapter_config.json.task_type")
    _track_candidate(candidates, "model_type", adapter_config.get("task_type"), "adapter_config.json", "adapter_config.json.task_type")

    owner_match = _extract_alias_value(combined_docs, OWNER_ALIASES)
    if owner_match:
        _set_if_missing(parsed, field_sources, field_evidence, "owner", owner_match["value"], "README Pattern", owner_match["evidence"])
        _track_candidate(candidates, "owner", owner_match["value"], "README Pattern", owner_match["evidence"])

    source_model_match = _extract_alias_value(combined_docs, SOURCE_ALIASES)
    if source_model_match:
        _set_if_missing(parsed, field_sources, field_evidence, "source_model", source_model_match["value"], "README Pattern", source_model_match["evidence"])
        _track_candidate(candidates, "source_model", source_model_match["value"], "README Pattern", source_model_match["evidence"])
        _set_if_missing(parsed, field_sources, field_evidence, "provenance", source_model_match["value"], "README Pattern", source_model_match["evidence"])
        _track_candidate(candidates, "provenance", source_model_match["value"], "README Pattern", source_model_match["evidence"])

    if parsed.get("source_model"):
        _set_if_missing(parsed, field_sources, field_evidence, "source", parsed["source_model"], field_sources.get("source_model"), field_evidence.get("source_model"))
        _track_candidate(candidates, "source", parsed["source_model"], field_sources.get("source_model"), field_evidence.get("source_model"))
        _set_if_missing(parsed, field_sources, field_evidence, "repository", parsed["source_model"], field_sources.get("source_model"), field_evidence.get("source_model"))
        _track_candidate(candidates, "repository", parsed["source_model"], field_sources.get("source_model"), field_evidence.get("source_model"))

    if not parsed.get("description") and readme_text.strip():
        description = readme_heading or readme_text.strip().splitlines()[0].lstrip("# ").strip()
        _set_if_missing(parsed, field_sources, field_evidence, "description", description, "README.md", "README heading or first line")
        _track_candidate(candidates, "description", description, "README.md", "README heading or first line")

    if not parsed.get("repository"):
        repository = parsed.get("source") if _looks_like_repository(parsed.get("source")) else None
        _set_if_missing(parsed, field_sources, field_evidence, "repository", repository, "source field", "Source field looked like a repository")
        _track_candidate(candidates, "repository", repository, "source field", "Source field looked like a repository")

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
        "description_present": bool(parsed.get("description")) or _contains_any(combined_docs, ["description", "overview", "summary"]),
        "limitations_present": bool(parsed.get("limitations")) or _contains_any(
            combined_docs,
            ["limitation", "limitations", "known issues", "out of scope", "not intended", "supports only", "does not", "requirements"],
        ),
        "provenance_present": bool(parsed.get("provenance") or parsed.get("source_model")) or _contains_any(
            combined_docs,
            ["training", "pretraining", "post-training", "fine-tuning", "provider", "huggingface.co", "github.com", "lineage"],
        ),
    }

    if parsed.get("source_model") and not parsed.get("provider"):
        provider = _source_model_provider(str(parsed["source_model"]))
        _set_if_missing(parsed, field_sources, field_evidence, "provider", provider, "Heuristic inference", "Provider inferred from source model namespace")
        _track_candidate(candidates, "provider", provider, "Heuristic inference", "Provider inferred from source model namespace")

    parsed["provenance_details"] = _normalize_provenance(parsed, field_sources, field_evidence)

    model_type_analysis = _detect_model_type({**metadata_file, **model_index, **adapter_config, **config}, readme_yaml, combined_docs, scan_result)
    parsed["detected_model_type"] = model_type_analysis["type"]
    parsed["model_type_confidence"] = model_type_analysis["confidence"]
    parsed["model_type_evidence"] = model_type_analysis["evidence"]

    field_confidence = {field: _source_confidence(source) for field, source in field_sources.items()}
    for field, confidence in field_confidence.items():
        parsed[f"{field}_confidence"] = confidence
        parsed[f"{field}_discovery_evidence"] = field_evidence.get(field)

    conflicts = _detect_conflicts(parsed, candidates)

    parsed["discovery"] = {
        "metadata_sources": [
            source for source, present in {
                "README.md": bool(readme_text),
                "README.md YAML front matter": bool(readme_yaml),
                "LICENSE": bool(license_file),
                "metadata.json": bool(metadata_file),
                "model_index.json": bool(model_index),
                "config.json": bool(config),
                "adapter_config.json": bool(adapter_config),
            }.items()
            if present
        ],
        "field_sources": field_sources,
        "field_confidence": field_confidence,
        "field_evidence": field_evidence,
        "normalized_fields": {
            field: {
                "value": parsed.get(field),
                "source": field_sources.get(field),
                "confidence": field_confidence.get(field, "Low"),
                "evidence": field_evidence.get(field),
            }
            for field in field_sources
        },
        "model_type": model_type_analysis,
        "provenance": parsed["provenance_details"],
        "conflicts": conflicts,
    }
    parsed["raw"] = {"config": config, "adapter_config": adapter_config, "model_index": model_index, "metadata": metadata_file}
    return parsed


def _read_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}

    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {"_parse_error": f"Invalid JSON in {path.name}"}


def _first_structured_value(data: dict[str, Any], aliases: list[str], source: str) -> tuple[Any, str | None]:
    for key in aliases:
        if key in data and data[key]:
            return data[key], source
    return None, None


def _read_markdown(folder: Path, filename: str) -> str:
    path = folder / filename
    if not path.exists():
        return ""
    return path.read_text(encoding="utf-8", errors="ignore")


def _parse_yaml_front_matter(text: str) -> dict[str, Any]:
    """Parse YAML front matter (between ``---`` delimiters) using PyYAML."""
    if not text.startswith("---"):
        return {}

    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}

    yaml_lines: list[str] = []
    for line in lines[1:]:
        if line.strip() == "---":
            break
        yaml_lines.append(line)
    else:
        # No closing --- found
        return {}

    yaml_block = "\n".join(yaml_lines)
    if not yaml_block.strip():
        return {}

    try:
        parsed = yaml.safe_load(yaml_block)
    except yaml.YAMLError:
        return {}

    if not isinstance(parsed, dict):
        return {}

    # Normalize: join list values into comma-separated strings so downstream
    # code that expects str values continues to work.
    result: dict[str, Any] = {}
    for key, value in parsed.items():
        if isinstance(value, list):
            result[str(key)] = ", ".join(str(item) for item in value)
        elif value is not None:
            result[str(key)] = str(value) if not isinstance(value, str) else value
    return result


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


def _extract_alias_value(text: str, aliases: list[str]) -> dict[str, str] | None:
    lines = text.splitlines()
    for index, line in enumerate(lines):
        normalized_line = _normalize_markdown_label(line)
        for alias in aliases:
            pattern = rf"^\s*(?:[-*]\s*)?{re.escape(alias)}\s*(?::|-|–|—)\s*(.*)$"
            match = re.match(pattern, normalized_line, flags=re.IGNORECASE)
            if not match:
                continue

            value = match.group(1).strip()
            if not value:
                value = _next_value_line(lines, index + 1)
            value = _clean_extracted_value(value)
            if value:
                return {
                    "value": value,
                    "evidence": f"README Pattern: {alias}",
                }
    return None


def _normalize_markdown_label(line: str) -> str:
    cleaned = line.strip()
    cleaned = re.sub(r"`([^`]+)`", r"\1", cleaned)
    cleaned = re.sub(r"\*\*([^*]+)\*\*", r"\1", cleaned)
    cleaned = re.sub(r"__([^_]+)__", r"\1", cleaned)
    return cleaned


def _next_value_line(lines: list[str], start_index: int) -> str:
    for line in lines[start_index:start_index + 4]:
        stripped = _normalize_markdown_label(line).strip()
        if not stripped or stripped.startswith("#"):
            continue
        return stripped.lstrip("-* ").strip()
    return ""


def _clean_extracted_value(value: str) -> str:
    value = value.strip().strip("'\"")
    value = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r"\1", value)
    value = value.split("  ")[0].strip()
    return value.rstrip(".")


def _extract_hf_repository(text: str) -> str | None:
    """Find the first HuggingFace *model* repository URL in *text*.

    Dataset, spaces, and other non-model URLs are deliberately skipped.
    """
    for match in HF_REPOSITORY_PATTERN.finditer(text):
        url = f"https://huggingface.co/{match.group(1)}"
        # Skip dataset / spaces / non-model namespaces
        if HF_DATASET_PATTERN.match(url):
            continue
        namespace = match.group(1).split("/", 1)[0].lower()
        if namespace in _HF_NON_MODEL_NAMESPACES:
            continue
        return url
    return None


def _repository_slug(repository: str | None) -> str | None:
    if not repository:
        return None
    match = HF_REPOSITORY_PATTERN.search(repository)
    if not match:
        return None
    slug = match.group(1)
    namespace = slug.split("/", 1)[0].lower()
    if namespace in _HF_NON_MODEL_NAMESPACES:
        return None
    return slug


def _track_candidate(
    candidates: dict[str, list[dict[str, Any]]],
    field: str,
    value: Any,
    source: str | None,
    evidence_text: str | None = None,
) -> None:
    """Record a candidate value for *field* regardless of whether it wins."""
    if not value:
        return
    if isinstance(value, str):
        value = value.strip()
        if not value:
            return
    candidates.setdefault(field, []).append({
        "value": value,
        "source": source or "Unknown",
        "evidence": evidence_text or source or "Unknown",
    })


def _detect_conflicts(
    parsed: dict,
    candidates: dict[str, list[dict[str, Any]]],
) -> list[dict[str, Any]]:
    """Return a list of conflict dicts for fields with divergent candidate values."""
    conflicts: list[dict[str, Any]] = []
    for field, entries in candidates.items():
        if len(entries) < 2:
            continue
        winning_value = parsed.get(field)
        if winning_value is None:
            continue
        winning_str = str(winning_value).strip().lower()
        winning_source = entries[0]["source"]
        for entry in entries[1:]:
            candidate_str = str(entry["value"]).strip().lower()
            if candidate_str != winning_str:
                conflicts.append({
                    "field": field,
                    "winning_value": winning_value,
                    "winning_source": winning_source,
                    "conflicting_value": entry["value"],
                    "conflicting_source": entry["source"],
                })
    return conflicts


def _set_if_missing(
    parsed: dict,
    sources: dict,
    evidence: dict,
    field: str,
    value: Any,
    source: str | None,
    evidence_text: str | None = None,
) -> None:
    if not value:
        return
    if isinstance(value, str):
        value = value.strip()
        if not value:
            return
    if not parsed.get(field):
        parsed[field] = value
        sources[field] = source or "Unknown"
        evidence[field] = evidence_text or source or "Unknown"


def _source_confidence(source: str | None) -> str:
    if not source:
        return "Low"
    return FIELD_SOURCE_CONFIDENCE.get(source, "Low")


def _source_model_provider(source_model: str) -> str | None:
    if "/" not in source_model:
        return source_model.strip() or None
    provider = source_model.split("/", 1)[0].strip()
    return provider or None


def _normalize_provenance(parsed: dict, sources: dict, evidence: dict) -> dict[str, Any]:
    source_model = parsed.get("source_model")
    provider = parsed.get("provider") or _source_model_provider(str(source_model)) if source_model else parsed.get("provider")
    status = "documented" if source_model or provider or parsed.get("provenance") else "not_documented"
    confidence_candidates = [
        _source_confidence(sources.get(field))
        for field in ("source_model", "provider", "provenance")
        if sources.get(field)
    ]
    confidence = _best_confidence(confidence_candidates)

    return {
        "source_model": source_model,
        "provider": provider,
        "provenance": status,
        "confidence": confidence,
        "evidence": evidence.get("source_model") or evidence.get("provenance") or evidence.get("provider"),
    }


def _best_confidence(confidences: list[str]) -> str:
    rank = {"High": 3, "Medium": 2, "Low": 1}
    if not confidences:
        return "Low"
    return max(confidences, key=lambda confidence: rank.get(confidence, 0))


def _detect_model_type(config: dict[str, Any], readme_yaml: dict[str, str], combined_docs: str, scan_result: dict) -> dict[str, Any]:
    model_type = str(config.get("model_type") or config.get("task_type") or readme_yaml.get("model_type") or "").lower()
    task = str(config.get("task") or config.get("pipeline_tag") or readme_yaml.get("pipeline_tag") or "").lower()
    architectures = config.get("architectures") or config.get("architecture") or []
    auto_mapping = config.get("auto_mapping", {})
    if not architectures and isinstance(auto_mapping, dict):
        architectures = auto_mapping.get("base_model_class") or []
    if isinstance(architectures, str):
        architectures = [architectures]
    architecture_text = " ".join(str(architecture).lower() for architecture in architectures)
    pipeline_tag = str(readme_yaml.get("pipeline_tag") or task or "").lower()
    library_name = str(readme_yaml.get("library_name") or config.get("library_name") or "").lower()
    file_text = " ".join(file.get("name", "").lower() for file in scan_result.get("files", []))
    docs = combined_docs.lower()
    evidence = []

    if model_type:
        evidence.append(f"model_type={model_type}")
    if task:
        evidence.append(f"task={task}")
    if architectures:
        evidence.extend(f"architecture={architecture}" for architecture in architectures)
    if pipeline_tag:
        evidence.append(f"pipeline_tag={pipeline_tag}")

    # Separate structured signals (high-confidence) from prose text (low-confidence).
    # Structured = architecture class names, pipeline_tag, model_type, library_name.
    # Prose = full README text — matches here are noisy and should not override structured signals.
    structured = " ".join([model_type, task, architecture_text, pipeline_tag, library_name])
    prose = " ".join([file_text, docs])

    detected = "Unknown"

    # --- Priority 1: Diffusion family (unambiguous structured signals) ---
    if ("scheduler" in structured and "transformer" in structured and "vae" in structured) or any(
        keyword in structured for keyword in ["text-to-video", "text to video", "video diffusion"]
    ):
        detected = "Text-to-Video Model"
    elif any(keyword in structured for keyword in ["diffusion", "stable-diffusion", "unet"]):
        detected = "Diffusion Model"
    elif "diffusion" in prose and "vae" in prose:
        detected = "Diffusion Model"

    # --- Priority 2: LLM (check BEFORE embedding — many LLM READMEs mention "embedding" in passing) ---
    elif any(keyword in structured for keyword in [
        "causallm", "conditionalgeneration", "text-generation", "text generation",
        "conversational", "chat", "causal",
    ]):
        detected = "Large Language Model"
    elif any(keyword in structured for keyword in ["llm", "qwen", "llama", "mistral", "gemma", "gpt", "phi"]):
        detected = "Large Language Model"
    elif "transformer" in structured and any(keyword in structured for keyword in ["generation", "language"]):
        detected = "Large Language Model"

    # --- Priority 3: Embedding model — only on structured signals, not prose ---
    elif any(keyword in structured for keyword in [
        "feature-extraction", "sentence-transformers", "sentence_transformers",
    ]):
        detected = "Embedding Model"
    elif library_name in ("sentence-transformers", "sentence_transformers"):
        detected = "Embedding Model"

    # --- Priority 4: Audio ---
    elif any(keyword in structured for keyword in ["audio", "speech", "whisper", "wav2vec", "text-to-speech"]):
        detected = "Audio Model"

    # --- Priority 5: Vision ---
    elif any(keyword in structured for keyword in [
        "vision", "image-classification", "object-detection", "clip", "vit",
        "image-to-text", "image-segmentation",
    ]):
        detected = "Vision Model"

    # --- Priority 6: Classification (e.g. text-classification fine-tunes) ---
    elif any(keyword in structured for keyword in ["text-classification", "token-classification", "ner"]):
        detected = "Classification Model"

    # --- Fallback: prose-based detection (low confidence) ---
    elif any(keyword in prose for keyword in ["causallm", "text-generation", "chat model", "language model"]):
        detected = "Large Language Model"
    elif any(keyword in prose for keyword in ["embedding model", "sentence encoder", "feature extraction"]):
        detected = "Embedding Model"

    structured_signals = bool(model_type or task or architectures or pipeline_tag)
    confidence = "Low"
    if detected != "Unknown":
        if structured_signals and any(keyword in structured for keyword in [
            "causallm", "text-generation", "diffusion", "feature-extraction",
            "text-classification", "speech", "image-classification",
        ]):
            confidence = "High"
        elif structured_signals:
            confidence = "Medium"
        else:
            confidence = "Low"

    return {
        "type": detected,
        "confidence": confidence,
        "evidence": evidence or ["No model type indicators found."],
    }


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


def _looks_like_repository(value: Any) -> bool:
    if not isinstance(value, str):
        return False
    lowered = value.lower()
    return "github.com" in lowered or "huggingface.co" in lowered or "/" in lowered
