from __future__ import annotations

import hashlib
import importlib
import zipfile
from pathlib import Path

import streamlit as st

import main as assessment_main
import modules.completeness as completeness_module
import modules.confidence_engine as confidence_module
import modules.decision_engine as decision_module
import modules.evidence_collector as evidence_module
import modules.file_scanner as file_scanner_module
import modules.metadata_discovery as metadata_discovery_module
import modules.metadata_parser as metadata_parser_module
import modules.report_generator as report_generator_module
import modules.risk_engine as risk_module
import modules.security_checker as security_module
import modules.source_classifier as source_module


MODEL_LIBRARY = Path("sample_models")
UPLOAD_LIBRARY = Path(".streamlit_uploads")
MAX_UPLOAD_BYTES = 200 * 1024 * 1024
ASSESSMENT_SCHEMA_VERSION = "metadata-discovery-v4"


def apply_page_styles() -> None:
    st.markdown(
        """
        <style>
        .block-container {
            padding-top: 1.5rem;
            padding-bottom: 2rem;
        }
        .section-title {
            margin-top: 1.25rem;
            margin-bottom: 0.5rem;
            font-size: 1.05rem;
            font-weight: 700;
        }
        .detail-line {
            margin: 0.15rem 0;
            color: #374151;
        }
        .muted-small {
            color: #6b7280;
            font-size: 0.85rem;
        }
        .summary-box {
            border: 1px solid #e5e7eb;
            border-radius: 8px;
            padding: 0.85rem 1rem;
            background: #ffffff;
            min-height: 6rem;
        }
        .summary-label {
            color: #6b7280;
            font-size: 0.8rem;
            margin-bottom: 0.25rem;
        }
        .summary-value {
            font-size: 1rem;
            font-weight: 700;
            color: #111827;
            overflow-wrap: anywhere;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def _reload_assessment_modules() -> None:
    for module in [
        file_scanner_module,
        metadata_discovery_module,
        metadata_parser_module,
        source_module,
        completeness_module,
        confidence_module,
        security_module,
        evidence_module,
        risk_module,
        decision_module,
        report_generator_module,
        assessment_main,
    ]:
        importlib.reload(module)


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


def _clear_assessment_state() -> None:
    for key in ("last_assessment", "last_report", "last_model_path", "assessment_schema_version"):
        st.session_state.pop(key, None)


def _invalidate_stale_assessment(model_path: Path | None) -> None:
    if "last_assessment" not in st.session_state:
        return

    current_path = str(Path(model_path).resolve()) if model_path else None
    previous_path = st.session_state.get("last_model_path")
    previous_schema = st.session_state.get("assessment_schema_version")

    if previous_schema != ASSESSMENT_SCHEMA_VERSION or (current_path and previous_path != current_path):
        _clear_assessment_state()


def _status_text(passed: bool) -> str:
    return "PASS" if passed else "FAIL"


def _severity_rank(check: dict) -> int:
    return {"HIGH": 0, "MEDIUM": 1, "LOW": 2}.get(check.get("severity", "LOW"), 3)


def _summary_box(label: str, value: object) -> str:
    return (
        '<div class="summary-box">'
        f'<div class="summary-label">{label}</div>'
        f'<div class="summary-value">{value}</div>'
        "</div>"
    )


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

    st.info(
        f"{confidence['level']} - {metadata.get('detected_model_type') or 'Unknown'} - "
        f"Publisher Reputation: {source['classification']}"
    )


def render_overview(assessment: dict) -> None:
    metadata = assessment["metadata"]
    risk = assessment["risk"]
    completeness = assessment["metadata_completeness"]
    confidence = assessment["confidence"]
    decision = assessment["decision"]
    source = assessment["source_analysis"]

    st.markdown('<div class="section-title">Executive Summary</div>', unsafe_allow_html=True)
    col1, col2, col3 = st.columns(3)
    col1.markdown(_summary_box("Final Decision", decision["decision"]), unsafe_allow_html=True)
    col2.markdown(_summary_box("Onboarding Risk", f"{risk['overall_level']} ({risk['overall_score']})"), unsafe_allow_html=True)
    col3.markdown(_summary_box("Assessment Confidence", f"{confidence['level']} ({confidence['score']}%)"), unsafe_allow_html=True)

    st.markdown(f"**Rationale:** {decision['rationale']}")

    st.markdown('<div class="section-title">Model Snapshot</div>', unsafe_allow_html=True)
    left, right = st.columns(2)
    with left:
        st.markdown(f'<p class="detail-line"><strong>Name:</strong> {metadata.get("model_name") or "Unknown"}</p>', unsafe_allow_html=True)
        st.markdown(f'<p class="detail-line"><strong>Type:</strong> {metadata.get("detected_model_type") or "Unknown"}</p>', unsafe_allow_html=True)
        st.markdown(f'<p class="detail-line"><strong>Version:</strong> {metadata.get("version") or "Unknown"}</p>', unsafe_allow_html=True)
        st.markdown(f'<p class="detail-line"><strong>Owner:</strong> {metadata.get("owner") or "Unknown"}</p>', unsafe_allow_html=True)
    with right:
        st.markdown(f'<p class="detail-line"><strong>Publisher Reputation:</strong> {source.get("classification") or "Unknown"}</p>', unsafe_allow_html=True)
        st.markdown(f'<p class="detail-line"><strong>Publisher:</strong> {source.get("publisher") or "Unknown"}</p>', unsafe_allow_html=True)
        st.markdown(f'<p class="detail-line"><strong>License:</strong> {metadata.get("license") or "Unknown"}</p>', unsafe_allow_html=True)
        st.markdown(f'<p class="detail-line"><strong>Source Model:</strong> {metadata.get("source_model") or "Not detected"}</p>', unsafe_allow_html=True)

    st.markdown('<div class="section-title">Assessment Scope</div>', unsafe_allow_html=True)
    scope_left, scope_right = st.columns(2)
    with scope_left:
        st.markdown("**Evaluated**")
        st.markdown("- Governance\n- Documentation\n- Supply Chain\n- Security Artifacts")
    with scope_right:
        st.markdown("**Not Evaluated**")
        st.markdown("- Model Safety\n- Hallucination Risk\n- Prompt Injection Resistance\n- Bias\n- Jailbreak Resistance\n- Data Leakage Risk")

    st.markdown('<div class="section-title">Risk By Domain</div>', unsafe_allow_html=True)
    st.dataframe(
        [
            {
                "Domain": domain,
                "Level": risk["domain_levels"].get(domain, "Low"),
                "Score": score,
            }
            for domain, score in risk["domain_scores"].items()
        ],
        use_container_width=True,
        hide_index=True,
    )

    render_completeness(assessment)


def render_completeness(assessment: dict) -> None:
    completeness = assessment["metadata_completeness"]
    tiers = completeness.get("tiers", {})

    st.markdown('<div class="section-title">Metadata Completeness</div>', unsafe_allow_html=True)
    if not tiers:
        st.metric("Overall Completeness", f"{completeness.get('percentage', 0)}%")
        return

    cols = st.columns(4)
    tier_order = ["required", "optional", "advanced"]
    for index, tier_name in enumerate(tier_order):
        tier = tiers.get(tier_name, {})
        cols[index].metric(
            tier.get("label", tier_name.title()),
            f"{tier.get('percentage', 0)}%",
            f"{tier.get('complete_fields', 0)}/{tier.get('total_fields', 0)} fields",
        )
    cols[3].metric("Overall", f"{completeness.get('percentage', 0)}%")


def render_checklist(assessment: dict) -> None:
    checks = sorted(assessment["checks"], key=lambda check: (not check["passed"], _severity_rank(check), check["category"]))
    passed_count = sum(1 for check in checks if check["passed"])
    failed_count = len(checks) - passed_count

    col1, col2, col3 = st.columns(3)
    col1.metric("Passed", passed_count)
    col2.metric("Failed", failed_count)
    col3.metric("Total Checks", len(checks))

    category_filter = st.multiselect(
        "Filter by category",
        options=sorted({check["category"] for check in checks}),
        default=sorted({check["category"] for check in checks}),
    )
    status_filter = st.segmented_control(
        "Status",
        options=["All", "Fail only", "Pass only"],
        default="All",
    )

    filtered_checks = [
        check for check in checks
        if check["category"] in category_filter
        and (
            status_filter == "All"
            or (status_filter == "Fail only" and not check["passed"])
            or (status_filter == "Pass only" and check["passed"])
        )
    ]

    st.dataframe(
        [
            {
                "Status": _status_text(check["passed"]),
                "Category": check["category"],
                "Check": check["label"],
                "Severity": check["severity"],
                "Evidence": check.get("evidence") or "Not available",
            }
            for check in filtered_checks
        ],
        use_container_width=True,
        hide_index=True,
    )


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


def render_metadata_discovery(assessment: dict) -> None:
    metadata = assessment["metadata"]
    discovery = metadata.get("discovery", {})
    field_sources = discovery.get("field_sources", {})
    field_confidence = discovery.get("field_confidence", {})
    field_evidence = discovery.get("field_evidence", {})

    st.markdown('<div class="section-title">Sources Inspected</div>', unsafe_allow_html=True)
    st.markdown(", ".join(discovery.get("metadata_sources", [])) or "No metadata sources detected.")

    st.markdown('<div class="section-title">Normalized Metadata Evidence</div>', unsafe_allow_html=True)
    if not field_sources:
        st.warning("No normalized metadata fields were discovered.")
        return

    st.dataframe(
        [
            {
                "Field": field.replace("_", " ").title(),
                "Value": ", ".join(str(item) for item in metadata.get(field, [])) if isinstance(metadata.get(field), list) else metadata.get(field),
                "Confidence": field_confidence.get(field, "Low"),
                "Source": source,
                "Evidence": field_evidence.get(field, "Not available"),
            }
            for field, source in sorted(field_sources.items())
        ],
        use_container_width=True,
        hide_index=True,
    )

    st.markdown('<div class="section-title">Model Type Detection</div>', unsafe_allow_html=True)
    model_type = discovery.get("model_type", {})
    st.markdown(f"**Detected Type:** {model_type.get('type', metadata.get('detected_model_type', 'Unknown'))}")
    st.markdown(f"**Confidence:** {model_type.get('confidence', metadata.get('model_type_confidence', 'Low'))}")
    st.markdown("**Evidence:**")
    for item in model_type.get("evidence", metadata.get("model_type_evidence", [])):
        st.markdown(f"- {item}")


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
    apply_page_styles()

    st.title("AI Model Security Assessment")
    st.caption("Local-first onboarding review for governance, documentation, supply chain, and security artifacts.")
    st.caption(f"Assessment engine: {ASSESSMENT_SCHEMA_VERSION}")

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

    _invalidate_stale_assessment(model_path)
    run_disabled = model_path is None

    col_run, col_clear = st.columns([1, 1])

    if col_run.button("Run assessment", type="primary", disabled=run_disabled):
        folder = Path(model_path) if model_path else None
        if folder is None or not folder.exists() or not folder.is_dir():
            st.error("Model folder does not exist.")
        elif not _has_model_files(folder):
            st.error("Model folder does not contain files to analyze.")
        else:
            _reload_assessment_modules()
            assessment = assessment_main.assess_model(folder)
            report = report_generator_module.generate_markdown_report(assessment)
            st.session_state["last_assessment"] = assessment
            st.session_state["last_report"] = report
            st.session_state["last_model_path"] = str(folder.resolve())
            st.session_state["assessment_schema_version"] = ASSESSMENT_SCHEMA_VERSION

    if col_clear.button("Clear current report"):
        _clear_assessment_state()
        st.rerun()

    if "last_assessment" in st.session_state and "last_report" in st.session_state:
        assessment = st.session_state["last_assessment"]
        report = st.session_state["last_report"]

        render_summary(assessment)

        overview_tab, checklist_tab, findings_tab, metadata_tab, files_tab, raw_tab = st.tabs(
            ["Overview", "Checklist", "Findings", "Metadata Evidence", "Files", "Raw Report"]
        )

        with overview_tab:
            render_overview(assessment)

        with checklist_tab:
            render_checklist(assessment)

        with findings_tab:
            render_findings_with_evidence(assessment)

        with metadata_tab:
            render_metadata_discovery(assessment)

        with files_tab:
            render_file_inventory(assessment)

        with raw_tab:
            st.download_button(
                "Download Markdown Report",
                data=report,
                file_name="model_security_assessment_report.md",
                mime="text/markdown",
            )
            st.markdown(report)


if __name__ == "__main__":
    main()
