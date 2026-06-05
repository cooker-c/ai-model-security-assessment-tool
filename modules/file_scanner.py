from __future__ import annotations

import hashlib
import json
from pathlib import Path


EXPECTED_FILES = {"config.json", "metadata.json", "README.md", "model_card.md", "model_index.json"}
MODEL_EXTENSIONS = {".bin", ".safetensors", ".pt", ".pth", ".onnx", ".gguf"}
MODEL_ARTIFACT_MANIFESTS = {"model.safetensors.index.json", "pytorch_model.bin.index.json"}

PICKLE_EXTENSIONS = {".pkl", ".pickle"}
EXECUTABLE_EXTENSIONS = {".exe", ".bat"}
SCRIPT_EXTENSIONS = {".ps1", ".sh"}
NATIVE_LIB_EXTENSIONS = {".dll", ".so", ".dylib"}
SCRIPT_LANG_EXTENSIONS = {".js", ".ts", ".php", ".rb", ".pl"}
WHL_EXTENSIONS = {".whl"}
ARCHIVE_EXTENSIONS = {".zip", ".tar.gz", ".tgz", ".gz"}

SECURITY_RELEVANT_EXTENSIONS = (
    PICKLE_EXTENSIONS | EXECUTABLE_EXTENSIONS | SCRIPT_EXTENSIONS |
    NATIVE_LIB_EXTENSIONS | SCRIPT_LANG_EXTENSIONS | WHL_EXTENSIONS | ARCHIVE_EXTENSIONS
)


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


def scan_model_folder(folder: Path, *, max_depth: int = 3) -> dict:
    if not folder.exists() or not folder.is_dir():
        raise FileNotFoundError(f"Model folder not found: {folder}")

    # Check for checksum files first
    checksum_file = None
    checksums = {}
    
    # Look for known checksum files at the root level of the folder (case-insensitively)
    if folder.exists() and folder.is_dir():
        for p in folder.iterdir():
            if p.is_file() and p.name.lower() in ("checksums.json", "sha256sums", ".sha256sums", "checksums.txt"):
                checksum_file = p
                break

    if checksum_file:
        try:
            content = checksum_file.read_text(encoding="utf-8")
            if checksum_file.name.lower() == "checksums.json":
                data = json.loads(content)
                for filename, h in data.items():
                    if isinstance(h, str):
                        if h.startswith("sha256:"):
                            h = h[7:]
                        norm_filename = filename.replace("\\", "/")
                        checksums[norm_filename] = h.strip().lower()
            else:
                for line in content.splitlines():
                    line = line.strip()
                    if not line or line.startswith("#"):
                        continue
                    parts = line.split(maxsplit=1)
                    if len(parts) == 2:
                        h, filename = parts
                        if filename.startswith("*"):
                            filename = filename[1:]
                        norm_filename = filename.replace("\\", "/")
                        if h.startswith("sha256:"):
                            h = h[7:]
                        checksums[norm_filename] = h.strip().lower()
        except Exception:
            # Gracefully ignore parsing errors
            pass

    files = []
    present_names = set()

    for path in sorted(folder.rglob("*")):
        if not path.is_file():
            continue
        if _relative_depth(path, folder) > max_depth:
            continue

        relative = path.relative_to(folder)
        present_names.add(path.name)
        
        # Support compound extensions like .tar.gz
        lower_name = path.name.lower()
        if lower_name.endswith(".tar.gz"):
            extension = ".tar.gz"
        else:
            extension = path.suffix.lower()

        file_sha256 = _sha256(path)
        
        # Determine checksum status
        rel_posix = str(relative).replace("\\", "/")
        checksum_status = "unchecked"
        if checksum_file:
            expected_hash = checksums.get(rel_posix) or checksums.get(path.name)
            if expected_hash:
                if file_sha256 == expected_hash:
                    checksum_status = "verified"
                else:
                    checksum_status = "mismatch"
            else:
                if path == checksum_file:
                    checksum_status = "verified"
                else:
                    checksum_status = "missing"

        files.append(
            {
                "name": path.name,
                "relative_path": str(relative),
                "path": str(path),
                "extension": extension,
                "size_bytes": path.stat().st_size,
                "sha256": file_sha256,
                "checksum_status": checksum_status,
                "is_model_artifact": extension in MODEL_EXTENSIONS,
                "is_model_artifact_manifest": path.name in MODEL_ARTIFACT_MANIFESTS,
                "is_pickle_artifact": extension in PICKLE_EXTENSIONS,
                "is_executable": extension in EXECUTABLE_EXTENSIONS,
                "is_script": extension in SCRIPT_EXTENSIONS,
                "is_native_lib": extension in NATIVE_LIB_EXTENSIONS,
                "is_script_lang": extension in SCRIPT_LANG_EXTENSIONS,
                "is_wheel": extension in WHL_EXTENSIONS,
                "is_archive": extension in ARCHIVE_EXTENSIONS,
                "is_security_relevant": extension in SECURITY_RELEVANT_EXTENSIONS,
            }
        )

    pickle_files = [file for file in files if file["is_pickle_artifact"]]
    executable_files = [file for file in files if file["is_executable"]]
    script_files = [file for file in files if file["is_script"]]
    native_lib_files = [file for file in files if file["is_native_lib"]]
    script_lang_files = [file for file in files if file["is_script_lang"]]
    wheel_files = [file for file in files if file["is_wheel"]]
    archive_files = [file for file in files if file["is_archive"]]

    checksum_mismatches = []
    checksum_missing = []
    
    if checksum_file:
        for f in files:
            if f["checksum_status"] == "mismatch":
                checksum_mismatches.append(f["relative_path"])
            elif f["checksum_status"] == "missing":
                checksum_missing.append(f["relative_path"])
        checksums_verified = len(checksum_mismatches) == 0
    else:
        checksums_verified = True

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
            "native_lib_files": native_lib_files,
            "script_lang_files": script_lang_files,
            "wheel_files": wheel_files,
            "archive_files": archive_files,
            "flagged_files": (
                pickle_files + executable_files + script_files +
                native_lib_files + script_lang_files + wheel_files + archive_files
            ),
        },
        "checksum_file_found": str(checksum_file.relative_to(folder)) if checksum_file else None,
        "checksums_verified": checksums_verified,
        "checksum_mismatches": checksum_mismatches,
        "checksum_missing": checksum_missing,
    }

