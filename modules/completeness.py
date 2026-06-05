from __future__ import annotations


WEIGHTED_METADATA_FIELDS = {
    "model_name": {"label": "Name", "weight": 2, "group": "Supporting"},
    "owner": {"label": "Owner", "weight": 10, "group": "Critical Governance"},
    "license": {"label": "License", "weight": 10, "group": "Critical Governance"},
    "source": {"label": "Source", "weight": 8, "group": "Critical Governance"},
    "version": {"label": "Version", "weight": 5, "group": "Important"},
    "repository": {"label": "Repository", "weight": 5, "group": "Important"},
    "provenance": {"label": "Provenance", "weight": 5, "group": "Important"},
    "description": {"label": "Description", "weight": 2, "group": "Supporting"},
    "intended_use": {"label": "Intended Use", "weight": 2, "group": "Supporting"},
    "architecture": {"label": "Architecture", "weight": 1, "group": "Informational"},
    "task": {"label": "Task", "weight": 1, "group": "Informational"},
    "detected_model_type": {"label": "Model Type", "weight": 1, "group": "Informational"},
    "contact": {"label": "Contact", "weight": 5, "group": "Critical Governance"},
    "data_sources": {"label": "Data Sources", "weight": 4, "group": "Important"},
    "evaluation_results": {"label": "Evaluation Results", "weight": 3, "group": "Important"},
    "deployment_environment": {"label": "Deployment Environment", "weight": 2, "group": "Supporting"},
    "bias_assessment": {"label": "Bias Assessment", "weight": 3, "group": "Important"},
}

GOVERNANCE_FIELDS = {
    "owner": "Owner",
    "license": "License",
    "source": "Source",
    "repository": "Repository",
    "provenance": "Provenance",
    "contact": "Contact",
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
    if field == "task":
        return _has_value(metadata.get("intended_use")) or _has_value(metadata.get("raw", {}).get("config", {}).get("task"))
    if field == "contact":
        return any(
            keyword in combined_text
            for keyword in ["contact", "email", "maintainer", "mailto:", "reach out", "author"]
        )
    if field == "data_sources":
        return any(
            keyword in combined_text
            for keyword in ["dataset", "datasets", "training data", "data source", "data lineage"]
        )
    if field == "evaluation_results":
        return any(
            keyword in combined_text
            for keyword in ["eval", "evaluation", "benchmark", "accuracy", "f1", "loss", "results"]
        )
    if field == "deployment_environment":
        return any(
            keyword in combined_text
            for keyword in ["deploy", "deployment", "environment", "runtime", "requirements"]
        )
    if field == "bias_assessment":
        return any(
            keyword in combined_text
            for keyword in ["bias", "fairness", "ethical", "toxicity", "discrimination"]
        )

    return False


def calculate_metadata_completeness(metadata: dict) -> dict:
    total_weight = sum(field["weight"] for field in WEIGHTED_METADATA_FIELDS.values())
    earned_weight = 0
    complete_count = 0
    field_results = {}
    weighted_fields = {}
    missing_fields = []
    group_results = {}

    for field, config in WEIGHTED_METADATA_FIELDS.items():
        present = _has_metadata_value(metadata, field)
        weight = config["weight"]
        group = config["group"]
        if present:
            earned_weight += weight
            complete_count += 1
        else:
            missing_fields.append(config["label"])

        field_results[config["label"]] = present
        weighted_fields[field] = {
            "label": config["label"],
            "present": present,
            "weight": weight,
            "group": group,
        }
        group_results.setdefault(group, {"label": group, "earned_weight": 0, "total_weight": 0, "fields": {}})
        group_results[group]["total_weight"] += weight
        group_results[group]["earned_weight"] += weight if present else 0
        group_results[group]["fields"][config["label"]] = present

    for group in group_results.values():
        group["percentage"] = round((group["earned_weight"] / group["total_weight"]) * 100)
        group["missing_fields"] = [
            label for label, present in group["fields"].items()
            if not present
        ]

    governance_readiness = calculate_governance_readiness(metadata)

    return {
        "percentage": round((earned_weight / total_weight) * 100),
        "complete_fields": complete_count,
        "total_fields": len(WEIGHTED_METADATA_FIELDS),
        "earned_weight": earned_weight,
        "total_weight": total_weight,
        "fields": field_results,
        "weighted_fields": weighted_fields,
        "missing_fields": missing_fields,
        "groups": group_results,
        "tiers": group_results,
        "governance_readiness": governance_readiness,
    }


def calculate_governance_readiness(metadata: dict) -> dict:
    fields = {
        label: _has_metadata_value(metadata, field)
        for field, label in GOVERNANCE_FIELDS.items()
    }
    critical_missing = [
        label for label in ("Owner", "License", "Source", "Contact")
        if not fields.get(label)
    ]
    important_missing = [
        label for label in ("Repository", "Provenance")
        if not fields.get(label)
    ]

    if len(critical_missing) >= 3:
        level = "Poor"
    elif {"Owner", "License"}.issubset(set(critical_missing)):
        level = "Poor"
    elif critical_missing:
        level = "Fair"
    elif important_missing:
        level = "Good"
    else:
        level = "Excellent"

    warnings = [
        f"{field} missing"
        for field in critical_missing
    ]

    return {
        "level": level,
        "fields": fields,
        "critical_missing": critical_missing,
        "important_missing": important_missing,
        "warnings": warnings,
        "eligible_for_approval": not critical_missing,
    }
