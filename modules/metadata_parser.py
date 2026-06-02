from __future__ import annotations

from pathlib import Path

from modules.metadata_discovery import discover_model_metadata


def parse_model_metadata(folder: Path, scan_result: dict) -> dict:
    return discover_model_metadata(folder, scan_result)
