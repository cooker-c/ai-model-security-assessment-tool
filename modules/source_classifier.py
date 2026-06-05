from __future__ import annotations

import json
from pathlib import Path

# Baseline default sets to fall back on if config is not available
DEFAULT_TRUSTED_SOURCE_KEYWORDS = {
    "huggingface.co",
    "hugging face official",
    "openai",
    "microsoft",
    "google",
    "github.com/openai",
    "github.com/microsoft",
    "github.com/google",
}

DEFAULT_TRUSTED_ORGANIZATIONS = {
    "meta",
    "meta-llama",
    "facebook",
    "microsoft",
    "google",
    "openai",
    "qwen",
    "qwenlm",
    "mistral",
    "mistralai",
    "deepseek",
    "anthropic",
    "nvidia",
    "stabilityai",
}

DEFAULT_INTERNAL_SOURCE_KEYWORDS = {
    "internal",
    "internal-ai-lab",
    "company",
    "enterprise",
    "private-registry",
}

DEFAULT_UNTRUSTED_SOURCE_KEYWORDS = {
    "unknown",
    "anonymous",
    "pastebin",
    "torrent",
    "unverified",
}


def load_trust_config(path: Path | None = None) -> tuple[set[str], set[str], set[str], set[str]]:
    if path is None:
        path = Path("rules/trust_config.json")
    if not path.is_file():
        return (
            DEFAULT_TRUSTED_SOURCE_KEYWORDS,
            DEFAULT_TRUSTED_ORGANIZATIONS,
            DEFAULT_INTERNAL_SOURCE_KEYWORDS,
            DEFAULT_UNTRUSTED_SOURCE_KEYWORDS
        )
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return (
            set(data.get("trusted_source_keywords", DEFAULT_TRUSTED_SOURCE_KEYWORDS)),
            set(data.get("trusted_organizations", DEFAULT_TRUSTED_ORGANIZATIONS)),
            set(data.get("internal_source_keywords", DEFAULT_INTERNAL_SOURCE_KEYWORDS)),
            set(data.get("untrusted_source_keywords", DEFAULT_UNTRUSTED_SOURCE_KEYWORDS))
        )
    except Exception:
        return (
            DEFAULT_TRUSTED_SOURCE_KEYWORDS,
            DEFAULT_TRUSTED_ORGANIZATIONS,
            DEFAULT_INTERNAL_SOURCE_KEYWORDS,
            DEFAULT_UNTRUSTED_SOURCE_KEYWORDS
        )


def _extract_hf_namespace(value: str) -> str | None:
    lowered = value.lower()
    marker = "huggingface.co/"
    if marker not in lowered:
        return None

    after_marker = value[lowered.index(marker) + len(marker):]
    path_parts = after_marker.split("/", 2)
    if not path_parts or not path_parts[0]:
        return None
    return path_parts[0].strip()


def _extract_registry_namespace(value: str) -> str | None:
    if "://" in value:
        return None
    parts = value.strip().split("/", 1)
    if len(parts) != 2 or not parts[0] or not parts[1]:
        return None
    return parts[0]


def _normalize_org(value: str | None) -> str:
    return (value or "").strip().lower()


def _publisher_reputation(publisher: str | None, source_classification: str, trusted_orgs: set[str]) -> str:
    normalized = _normalize_org(publisher)
    if normalized in trusted_orgs:
        return "Trusted Organization"
    if source_classification == "Internal":
        return "Internal Publisher"
    if source_classification == "Community":
        return "Community Publisher"
    return "Unknown Publisher"


def classify_source(metadata: dict) -> dict:
    trusted_src, trusted_orgs, internal_src, untrusted_src = load_trust_config()

    documentation = metadata.get("documentation", {})
    source = metadata.get("source") or metadata.get("repository") or ""
    source_text = str(source).strip()
    owner = str(metadata.get("owner") or "").strip()
    source_model = str(metadata.get("source_model") or "").strip()
    evidence_text = " ".join(
        str(value)
        for value in [
            source_text,
            metadata.get("repository"),
            source_model,
            owner,
            documentation.get("combined_text"),
        ]
        if value
    )
    lowered = evidence_text.lower()
    namespace = (
        _extract_hf_namespace(source_text)
        or _extract_hf_namespace(str(metadata.get("repository") or ""))
        or _extract_registry_namespace(source_model)
    )
    registry_namespace = _extract_registry_namespace(source_text)
    normalized_owner = _normalize_org(namespace or owner or registry_namespace or source_text)

    if not source_text:
        if "huggingface.co" in lowered:
            source_classification = "Community"
            trust_level = "Trusted"
            confidence = "Medium"
            reason = "Documentation contains Hugging Face repository evidence."
        else:
            source_classification = "Unknown"
            trust_level = "Unknown"
            confidence = "High"
            reason = "No source or repository information was provided."
    elif any(keyword in lowered for keyword in untrusted_src):
        source_classification = "Untrusted"
        trust_level = "Untrusted"
        confidence = "High"
        reason = "The source contains indicators commonly associated with untrusted distribution."
    elif normalized_owner in trusted_orgs:
        source_classification = "Trusted"
        trust_level = "Trusted"
        confidence = "High"
        reason = "The repository owner matches a known model publisher or major AI organization."
    elif any(keyword in lowered for keyword in trusted_src):
        source_classification = "Trusted"
        trust_level = "Trusted"
        confidence = "Medium"
        reason = "The source is hosted by a recognized model platform or verified software provider."
    elif any(keyword in lowered for keyword in internal_src):
        source_classification = "Internal"
        trust_level = "Trusted"
        confidence = "High"
        reason = "The source appears to be an internal organization or private model registry path."
    elif "huggingface.co" in lowered:
        source_classification = "Community"
        trust_level = "Trusted"
        confidence = "Medium"
        reason = "The source is hosted on Hugging Face, but the publisher is not in the local trusted organization list."
    elif source_model and _extract_registry_namespace(source_model):
        source_classification = "Community"
        trust_level = "Trusted"
        confidence = "Medium"
        reason = "A model registry-style source model was documented, but the publisher is not in the local trusted organization list."
    elif "/" in source_text and "://" not in source_text:
        source_classification = "Community"
        trust_level = "Trusted"
        confidence = "Medium"
        reason = "The source appears to be a community or registry namespace that should be reviewed locally."
    else:
        source_classification = "Unknown"
        trust_level = "Unknown"
        confidence = "Low"
        reason = "The source was provided but could not be classified as trusted locally."

    publisher = namespace or owner or registry_namespace or (source_text if normalized_owner in trusted_orgs else None)
    publisher_reputation = _publisher_reputation(publisher, source_classification, trusted_orgs)

    return {
        "source": source_text or None,
        "classification": source_classification,
        "source_classification": source_classification,
        "source_confidence": confidence,
        "trust_level": trust_level,
        "publisher": publisher or None,
        "publisher_reputation": publisher_reputation,
        "reason": reason,
    }
