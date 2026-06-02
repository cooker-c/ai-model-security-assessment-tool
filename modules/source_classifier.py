from __future__ import annotations


TRUSTED_SOURCE_KEYWORDS = {
    "huggingface.co",
    "openai",
    "microsoft",
    "google",
    "github.com/openai",
    "github.com/microsoft",
    "github.com/google",
}

TRUSTED_ORGANIZATIONS = {
    "meta",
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

UNTRUSTED_SOURCE_KEYWORDS = {
    "unknown",
    "anonymous",
    "pastebin",
    "torrent",
    "unverified",
}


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


def classify_source(metadata: dict) -> dict:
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
    normalized_owner = _normalize_org(namespace or owner)

    if not source_text:
        if "huggingface.co" in lowered:
            classification = "Community Publisher"
            trust_level = "Trusted"
            reason = "Documentation contains Hugging Face repository evidence."
        else:
            classification = "Unknown Publisher"
            trust_level = "Unknown"
            reason = "No source or repository information was provided."
    elif any(keyword in lowered for keyword in UNTRUSTED_SOURCE_KEYWORDS):
        classification = "Unknown Publisher"
        trust_level = "Untrusted"
        reason = "The source contains indicators commonly associated with untrusted distribution."
    elif normalized_owner in TRUSTED_ORGANIZATIONS:
        classification = "Trusted Organization"
        trust_level = "Trusted"
        reason = "The repository owner matches a known model publisher or major AI organization."
    elif any(keyword in lowered for keyword in TRUSTED_SOURCE_KEYWORDS):
        classification = "Verified Publisher"
        trust_level = "Trusted"
        reason = "The source is hosted by a recognized model platform or verified software provider."
    elif "huggingface.co" in lowered:
        classification = "Community Publisher"
        trust_level = "Trusted"
        reason = "The source is hosted on Hugging Face, but the publisher is not in the local trusted organization list."
    elif source_model and _extract_registry_namespace(source_model):
        classification = "Community Publisher"
        trust_level = "Trusted"
        reason = "A model registry-style source model was documented, but the publisher is not in the local trusted organization list."
    elif "/" in source_text and "://" not in source_text:
        classification = "Unknown Publisher"
        trust_level = "Unknown"
        reason = "The source appears to be an internal or registry path that needs local validation."
    else:
        classification = "Unknown Publisher"
        trust_level = "Unknown"
        reason = "The source was provided but could not be classified as trusted locally."

    return {
        "source": source_text or None,
        "classification": classification,
        "trust_level": trust_level,
        "publisher": namespace or owner or None,
        "reason": reason,
    }
