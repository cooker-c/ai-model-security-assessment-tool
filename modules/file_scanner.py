from __future__ import annotations

import hashlib
from pathlib import Path


EXPECTED_FILES = {"config.json", "metadata.json", "README.md", "model_card.md"}
MODEL_EXTENSIONS = {".bin", ".safetensors", ".pt", ".pth", ".onnx", ".gguf"}


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def scan_model_folder(folder: Path) -> dict:
    if not folder.exists() or not folder.is_dir():
        raise FileNotFoundError(f"Model folder not found: {folder}")

    files = []
    present_names = set()

    for path in sorted(folder.iterdir()):
        if not path.is_file():
            continue

        present_names.add(path.name)
        files.append(
            {
                "name": path.name,
                "path": str(path),
                "extension": path.suffix.lower(),
                "size_bytes": path.stat().st_size,
                "sha256": _sha256(path),
                "is_model_artifact": path.suffix.lower() in MODEL_EXTENSIONS,
            }
        )

    return {
        "folder": str(folder),
        "files": files,
        "present_files": sorted(present_names),
        "missing_expected_files": sorted(EXPECTED_FILES - present_names),
        "model_artifacts": [file for file in files if file["is_model_artifact"]],
    }
