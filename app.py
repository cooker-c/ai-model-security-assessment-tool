from __future__ import annotations

import hashlib
import zipfile
from pathlib import Path

import streamlit as st

from main import assess_model
from modules.report_generator import generate_markdown_report


MODEL_LIBRARY = Path("sample_models")
UPLOAD_LIBRARY = Path(".streamlit_uploads")
MAX_UPLOAD_BYTES = 200 * 1024 * 1024


def find_model_folders(library_path: Path) -> list[Path]:
    if not library_path.exists() or not library_path.is_dir():
        return []
    return sorted(path for path in library_path.iterdir() if path.is_dir())


def prepare_uploaded_model(uploaded_file) -> Path:
    file_bytes = uploaded_file.getvalue()
    if len(file_bytes) > MAX_UPLOAD_BYTES:
        raise ValueError("Uploaded package is too large for lightweight local analysis.")

    digest = hashlib.sha256(file_bytes).hexdigest()[:12]
    safe_stem = Path(uploaded_file.name).stem.replace(" ", "_")
    extract_root = UPLOAD_LIBRARY / f"{safe_stem}_{digest}"

    if not extract_root.exists():
        extract_root.mkdir(parents=True, exist_ok=True)
        archive_path = extract_root / "model_package.zip"
        archive_path.write_bytes(file_bytes)
        _safe_extract_zip(archive_path, extract_root)

    return _detect_model_root(extract_root)


def _safe_extract_zip(archive_path: Path, destination: Path) -> None:
    destination_root = destination.resolve()
    with zipfile.ZipFile(archive_path) as archive:
        members = [member for member in archive.infolist() if not member.is_dir()]
        if not members:
            raise ValueError("Uploaded archive does not contain model files.")

        for member in archive.infolist():
            member_path = Path(member.filename)
            if member_path.is_absolute() or ".." in member_path.parts:
                raise ValueError("Uploaded archive contains an unsafe file path.")

            target_path = (destination / member.filename).resolve()
            if not str(target_path).startswith(str(destination_root)):
                raise ValueError("Uploaded archive attempted to write outside the upload folder.")

        archive.extractall(destination)


def _detect_model_root(extract_root: Path) -> Path:
    candidates = [
        path for path in extract_root.iterdir()
        if path.is_dir() and path.name != "__MACOSX"
    ]
    root_files = [
        path for path in extract_root.iterdir()
        if path.is_file() and path.name != "model_package.zip"
    ]

    if len(candidates) == 1 and not root_files:
        return candidates[0]
    return extract_root


def _has_model_files(folder: Path) -> bool:
    return folder.exists() and folder.is_dir() and any(path.is_file() for path in folder.iterdir())


def render_summary(assessment: dict) -> None:
    risk = assessment["risk"]
    metadata = assessment["metadata"]
    completeness = assessment["metadata_completeness"]
    confidence = assessment["confidence"]
    decision = assessment["decision"]
    source = assessment["source_analysis"]

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Model", metadata.get("model_name") or "Unknown")
    col2.metric("Decision", decision["decision"])
    col3.metric("Onboarding Risk", risk["overall_level"])
    col4.metric("Completeness", f"{completeness['percentage']}%")

    st.info(f"{confidence['level']} - Source: {source['classification']}")


def render_findings_with_evidence(assessment: dict) -> None:
    failed_checks = [check for check in assessment["checks"] if check["status"] == "FAIL"]
    if not failed_checks:
        st.success("No open findings were identified.")
        return

    for check in failed_checks:
        title = f"{check['category']} - {check['label']} ({check['severity']})"
        with st.expander(title, expanded=check["severity"] == "HIGH"):
            st.markdown(f"**Finding:** {check['finding']}")
            st.markdown(f"**Impact:** {check['impact']}")
            st.markdown(f"**Recommendation:** {check['recommendation']}")
            st.markdown(f"**Evidence:** {check['evidence'] or 'Not available'}")

            evidence = check.get("evidence_snippet", {})
            st.caption(evidence.get("note") or "No evidence note available.")
            snippet = evidence.get("snippet")
            if snippet:
                st.code(snippet, language="text")


def render_file_inventory(assessment: dict) -> None:
    files = assessment["scan"].get("files", [])
    if not files:
        st.warning("No files were detected in the selected model folder.")
        return

    st.dataframe(
        [
            {
                "File": file["name"],
                "Extension": file["extension"] or "(none)",
                "Size": file["size_bytes"],
                "SHA256": file["sha256"],
                "Model Artifact": file.get("is_model_artifact", False),
                "Artifact Manifest": file.get("is_model_artifact_manifest", False),
                "Security Relevant": file.get("is_security_relevant", False),
            }
            for file in files
        ],
        use_container_width=True,
        hide_index=True,
    )


def main() -> None:
    st.set_page_config(page_title="AI Model Security Assessment", layout="wide")

    st.title("AI Model Security Assessment")
    st.caption("Local-first onboarding review for governance, documentation, supply chain, and security artifacts.")

    model_folders = find_model_folders(MODEL_LIBRARY)
    source_mode = st.radio(
        "Model source",
        ["Sample library", "Upload package", "Local path"],
        horizontal=True,
    )

    model_path = None

    if source_mode == "Sample library" and model_folders:
        selected_model = st.selectbox(
            "Model folder",
            options=model_folders,
            format_func=lambda path: path.name,
        )
        model_path = Path(st.text_input("Selected path", value=str(selected_model)))
    elif source_mode == "Sample library":
        st.warning("No model folders found in sample_models.")
        model_path = Path(st.text_input("Model folder path", value=str(MODEL_LIBRARY / "Sample1")))
    elif source_mode == "Upload package":
        uploaded_package = st.file_uploader("Upload model folder package", type=["zip"])
        if uploaded_package:
            try:
                model_path = prepare_uploaded_model(uploaded_package)
                st.success(f"Prepared package: {model_path}")
            except (ValueError, zipfile.BadZipFile) as error:
                st.error(str(error))
    else:
        model_path = Path(st.text_input("Model folder path", value=str(MODEL_LIBRARY / "Sample1")))

    run_disabled = model_path is None

    if st.button("Run assessment", type="primary", disabled=run_disabled):
        folder = Path(model_path) if model_path else None
        if folder is None or not folder.exists() or not folder.is_dir():
            st.error("Model folder does not exist.")
        elif not _has_model_files(folder):
            st.error("Model folder does not contain files to analyze.")
        else:
            assessment = assess_model(folder)
            report = generate_markdown_report(assessment)
            st.session_state["last_assessment"] = assessment
            st.session_state["last_report"] = report

    if "last_assessment" in st.session_state and "last_report" in st.session_state:
        assessment = st.session_state["last_assessment"]
        report = st.session_state["last_report"]

        render_summary(assessment)

        report_tab, findings_tab, files_tab = st.tabs(["Report", "Findings Evidence", "Files"])

        with report_tab:
            st.markdown(report)
            st.download_button(
                "Download Markdown Report",
                data=report,
                file_name="model_security_assessment_report.md",
                mime="text/markdown",
            )

        with findings_tab:
            render_findings_with_evidence(assessment)

        with files_tab:
            render_file_inventory(assessment)


if __name__ == "__main__":
    main()
