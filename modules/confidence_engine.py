from __future__ import annotations


def calculate_assessment_confidence(metadata: dict, completeness: dict, source_analysis: dict) -> dict:
    documentation = metadata.get("documentation", {})
    score = 0
    factors = []

    metadata_percentage = completeness.get("percentage", 0)
    if metadata_percentage >= 80:
        score += 40
        factors.append("Metadata is mostly complete.")
    elif metadata_percentage >= 50:
        score += 25
        factors.append("Metadata is partially complete.")
    else:
        score += 10
        factors.append("Metadata has major gaps.")

    if documentation.get("readme_present") and documentation.get("model_card_available"):
        score += 35
        factors.append("README and model card evidence are available.")
    elif documentation.get("readme_present") or documentation.get("model_card_available"):
        score += 20
        factors.append("Some documentation is available.")
    else:
        score += 5
        factors.append("Documentation is missing.")

    if source_analysis.get("classification") == "Trusted":
        score += 25
        factors.append("Source is classified as trusted.")
    elif source_analysis.get("source"):
        score += 15
        factors.append("Source is documented but not locally trusted.")
    else:
        score += 0
        factors.append("Source information is missing.")

    if score >= 80:
        level = "High Confidence"
    elif score >= 50:
        level = "Medium Confidence"
    else:
        level = "Low Confidence"

    return {
        "score": min(score, 100),
        "level": level,
        "factors": factors,
    }
