from __future__ import annotations


COMPLETENESS_TIERS = {
    "required": {
        "label": "Required",
        "weight": 50,
        "fields": {
            "model_name": "Name",
            "license": "License",
            "source": "Source",
            "repository": "Repository",
        },
    },
    "optional": {
        "label": "Optional",
        "weight": 30,
        "fields": {
            "owner": "Owner",
            "version": "Version or Release Identifier",
            "description": "Description",
            "intended_use": "Intended Use",
        },
    },
    "advanced": {
        "label": "Advanced",
        "weight": 20,
        "fields": {
            "provenance": "Provenance",
            "limitations": "Limitations",
            "detected_model_type": "Detected Model Type",
        },
    },
}


def _has_value(value: object) -> bool:
    if isinstance(value, str):
        stripped = value.strip()
        return bool(stripped) and stripped.lower() not in {"unknown", "not available", "none"}
    return value is not None


def _has_metadata_value(metadata: dict, field: str) -> bool:
    if _has_value(metadata.get(field)):
        return True

    documentation = metadata.get("documentation", {})
    combined_text = str(documentation.get("combined_text") or "").lower()

    if field == "limitations":
        return bool(documentation.get("limitations_present"))
    if field == "provenance":
        return any(
            keyword in combined_text
            for keyword in ["training", "fine-tuning", "provider", "huggingface.co", "github.com", "lineage"]
        )
    if field == "detected_model_type":
        return _has_value(metadata.get("detected_model_type"))

    return False


def calculate_metadata_completeness(metadata: dict) -> dict:
    tier_results = {}
    weighted_score = 0
    total_complete = 0
    total_fields = 0
    all_fields = {}
    missing_fields = []

    for tier_name, tier in COMPLETENESS_TIERS.items():
        fields = tier["fields"]
        field_results = {
            label: _has_metadata_value(metadata, field)
            for field, label in fields.items()
        }
        complete_count = sum(1 for present in field_results.values() if present)
        tier_percentage = round((complete_count / len(field_results)) * 100)
        weighted_score += tier_percentage * tier["weight"] / 100
        total_complete += complete_count
        total_fields += len(field_results)
        all_fields.update(field_results)
        missing_fields.extend(label for label, present in field_results.items() if not present)

        tier_results[tier_name] = {
            "label": tier["label"],
            "percentage": tier_percentage,
            "complete_fields": complete_count,
            "total_fields": len(field_results),
            "fields": field_results,
            "missing_fields": [label for label, present in field_results.items() if not present],
        }

    return {
        "percentage": round(weighted_score),
        "complete_fields": total_complete,
        "total_fields": total_fields,
        "fields": all_fields,
        "missing_fields": missing_fields,
        "tiers": tier_results,
    }
