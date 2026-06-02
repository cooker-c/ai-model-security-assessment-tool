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

UNTRUSTED_SOURCE_KEYWORDS = {
    "unknown",
    "anonymous",
    "pastebin",
    "torrent",
    "unverified",
}


def classify_source(metadata: dict) -> dict:
    documentation = metadata.get("documentation", {})
    source = metadata.get("source") or metadata.get("repository") or ""
    source_text = str(source).strip()
    evidence_text = " ".join(
        str(value)
        for value in [
            source_text,
            metadata.get("repository"),
            documentation.get("combined_text"),
        ]
        if value
    )
    lowered = evidence_text.lower()

    if not source_text:
        if "huggingface.co" in lowered:
            classification = "Trusted"
            reason = "Documentation contains Hugging Face repository evidence."
        else:
            classification = "Unknown"
            reason = "No source or repository information was provided."
    elif any(keyword in lowered for keyword in UNTRUSTED_SOURCE_KEYWORDS):
        classification = "Untrusted"
        reason = "The source contains indicators commonly associated with untrusted distribution."
    elif any(keyword in lowered for keyword in TRUSTED_SOURCE_KEYWORDS):
        classification = "Trusted"
        reason = "The source matches a trusted provider or known verified organization pattern."
    elif "/" in source_text and "://" not in source_text:
        classification = "Unknown"
        reason = "The source appears to be an internal or registry path that needs local validation."
    else:
        classification = "Unknown"
        reason = "The source was provided but could not be classified as trusted locally."

    return {
        "source": source_text or None,
        "classification": classification,
        "reason": reason,
    }
