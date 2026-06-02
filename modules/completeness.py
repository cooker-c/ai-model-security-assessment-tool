from __future__ import annotations


COMPLETENESS_FIELDS = {
    "model_name": "Name",
    "version": "Version",
    "owner": "Owner",
    "license": "License",
    "source": "Source",
    "description": "Description",
}


def _has_value(value: object) -> bool:
    if isinstance(value, str):
        return bool(value.strip())
    return value is not None


def calculate_metadata_completeness(metadata: dict) -> dict:
    field_results = {
        label: _has_value(metadata.get(field))
        for field, label in COMPLETENESS_FIELDS.items()
    }
    complete_count = sum(1 for present in field_results.values() if present)
    percentage = round((complete_count / len(field_results)) * 100)

    return {
        "percentage": percentage,
        "complete_fields": complete_count,
        "total_fields": len(field_results),
        "fields": field_results,
        "missing_fields": [field for field, present in field_results.items() if not present],
    }
