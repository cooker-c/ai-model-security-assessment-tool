from __future__ import annotations

import hashlib
from pathlib import Path


EXPECTED_FILES = {"config.json", "metadata.json", "README.md", "model_card.md", "model_index.json"}
MODEL_EXTENSIONS = {".bin", ".safetensors", ".pt", ".pth", ".onnx", ".gguf"}
MODEL_ARTIFACT_MANIFESTS = {"model.safetensors.index.json", "pytorch_model.bin.index.json"}
PICKLE_EXTENSIONS = {".pkl", ".pickle"}
EXECUTABLE_EXTENSIONS = {".exe", ".bat"}
SCRIPT_EXTENSIONS = {".ps1", ".sh"}
SECURITY_RELEVANT_EXTENSIONS = PICKLE_EXTENSIONS | EXECUTABLE_EXTENSIONS | SCRIPT_EXTENSIONS

MAX_SCAN_DEPTH = 3


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _relative_depth(path: Path, root: Path) -> int:
    """Return the number of directory levels between *path* and *root*."""
    try:
        return len(path.relative_to(root).parts) - 1
    except ValueError:
        return 0


def scan_model_folder(folder: Path, *, max_depth: int = MAX_SCAN_DEPTH) -> dict:
    if not folder.exists() or not folder.is_dir():
        raise FileNotFoundError(f"Model folder not found: {folder}")

    files = []
    present_names = set()

    for path in sorted(folder.rglob("*")):
        if not path.is_file():
            continue
        if _relative_depth(path, folder) > max_depth:
            continue

        relative = path.relative_to(folder)
        present_names.add(path.name)
        extension = path.suffix.lower()
        files.append(
            {
                "name": path.name,
                "relative_path": str(relative),
                "path": str(path),
                "extension": extension,
                "size_bytes": path.stat().st_size,
                "sha256": _sha256(path),
                "is_model_artifact": extension in MODEL_EXTENSIONS,
                "is_model_artifact_manifest": path.name in MODEL_ARTIFACT_MANIFESTS,
                "is_pickle_artifact": extension in PICKLE_EXTENSIONS,
                "is_executable": extension in EXECUTABLE_EXTENSIONS,
                "is_script": extension in SCRIPT_EXTENSIONS,
                "is_security_relevant": extension in SECURITY_RELEVANT_EXTENSIONS,
            }
        )

    pickle_files = [file for file in files if file["is_pickle_artifact"]]
    executable_files = [file for file in files if file["is_executable"]]
    script_files = [file for file in files if file["is_script"]]

    return {
        "folder": str(folder),
        "files": files,
        "present_files": sorted(present_names),
        "missing_expected_files": sorted(EXPECTED_FILES - present_names),
        "model_artifacts": [file for file in files if file["is_model_artifact"]],
        "model_artifact_manifests": [file for file in files if file["is_model_artifact_manifest"]],
        "security_artifacts": {
            "pickle_files": pickle_files,
            "executable_files": executable_files,
            "script_files": script_files,
            "flagged_files": pickle_files + executable_files + script_files,
        },
    }
