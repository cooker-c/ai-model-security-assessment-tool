from __future__ import annotations

import hashlib
import html
import importlib
import zipfile
from pathlib import Path
from typing import Sequence

import streamlit as st

import main as assessment_main
import modules.completeness as completeness_module
import modules.confidence_engine as confidence_module
import modules.decision_engine as decision_module
import modules.evidence_collector as evidence_module
import modules.file_scanner as file_scanner_module
import modules.analyst_notes as analyst_notes_module
import modules.metadata_discovery as metadata_discovery_module
import modules.metadata_parser as metadata_parser_module
import modules.nist_mapping as nist_mapping_module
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
        @import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500;600;700&family=Space+Grotesk:wght@500;600;700&display=swap');

        :root {
            --bg: #0a0d12;
            --surface: #111620;
            --surface-2: #0f141d;
            --border: #1e2736;
            --cyan: #00d4ff;
            --orange: #f97316;
            --amber: #f59e0b;
            --yellow: #eab308;
            --red: #ef4444;
            --green: #22c55e;
            --text: #e2e8f0;
            --muted: #64748b;
        }

        html, body, [data-testid="stAppViewContainer"], [data-testid="stApp"] {
            background: var(--bg) !important;
            color: var(--text) !important;
        }

        [data-testid="stHeader"], [data-testid="stToolbar"] {
            background: transparent !important;
        }

        .block-container {
            padding-top: 1.1rem;
            padding-bottom: 2rem;
            max-width: 1440px;
        }

        body, p, div, label, span {
            font-family: 'Space Grotesk', system-ui, sans-serif;
        }

        code, pre, textarea, input, .mono, .card-value, .cyber-table td {
            font-family: 'IBM Plex Mono', ui-monospace, SFMono-Regular, Menlo, monospace !important;
        }

        .cyber-topbar {
            display: flex;
            justify-content: space-between;
            align-items: center;
            padding: 0.35rem 0 1rem 0;
            border-bottom: 1px solid rgba(0, 212, 255, 0.6);
            margin-bottom: 1.2rem;
        }

        .cyber-title {
            color: var(--cyan);
            font-family: 'IBM Plex Mono', ui-monospace, monospace;
            font-size: 0.95rem;
            font-weight: 700;
            letter-spacing: 0.18em;
        }

        .cyber-subtitle {
            color: var(--muted);
            font-size: 0.88rem;
            margin-top: 0.35rem;
            letter-spacing: 0.02em;
        }

        .deploy-pill {
            color: var(--cyan);
            border: 1px solid rgba(0, 212, 255, 0.65);
            border-radius: 999px;
            padding: 0.55rem 1rem;
            font-family: 'IBM Plex Mono', monospace;
            font-weight: 700;
            font-size: 0.78rem;
            letter-spacing: 0.08em;
            box-shadow: 0 0 24px rgba(0, 212, 255, 0.18);
            background: rgba(0, 212, 255, 0.08);
        }

        .cyber-card, .summary-box, div[data-testid="stExpander"] {
            background: var(--surface) !important;
            border: 1px solid var(--border) !important;
            border-radius: 6px !important;
            box-shadow: 0 0 0 1px #1e2736;
        }

        .cyber-card {
            padding: 1.25rem;
            min-height: 7rem;
            transition: border-color 120ms ease, box-shadow 120ms ease;
        }

        .cyber-card:hover {
            border-color: rgba(0, 212, 255, 0.2) !important;
            box-shadow: 0 0 0 1px rgba(0, 212, 255, 0.2);
        }

        .accent-safe { border-left: 3px solid var(--green) !important; }
        .accent-warning { border-left: 3px solid var(--yellow) !important; }
        .accent-high { border-left: 3px solid var(--orange) !important; }
        .accent-critical,
        .accent-danger { border-left: 3px solid var(--red) !important; }
        .accent-neutral { border-left: 3px solid var(--border) !important; }

        .card-label, .section-title {
            text-transform: uppercase;
            letter-spacing: 0.15em;
            font-size: 0.65rem;
            font-weight: 700;
            color: var(--muted);
        }

        .card-value {
            margin-top: 0.65rem;
            color: var(--text);
            font-size: 1.45rem;
            font-weight: 700;
            line-height: 1.15;
            overflow-wrap: anywhere;
        }

        .card-detail {
            margin-top: 0.6rem;
            color: var(--muted);
            font-size: 0.78rem;
        }

        .section-title {
            margin-top: 1.35rem;
            margin-bottom: 0.7rem;
        }

        .detail-line {
            margin: 0.25rem 0;
            color: var(--text);
            background: rgba(255, 255, 255, 0.015);
            border-bottom: 1px solid rgba(30, 39, 54, 0.6);
            padding: 0.55rem 0;
        }

        .detail-line strong {
            display: inline-block;
            width: 11rem;
            color: var(--muted);
            text-transform: uppercase;
            letter-spacing: 0.08em;
            font-size: 0.68rem;
        }

        .summary-box {
            padding: 0.85rem 1rem;
            min-height: 6rem;
        }

        .summary-label {
            color: var(--muted);
            font-size: 0.8rem;
            margin-bottom: 0.25rem;
        }

        .summary-value {
            font-size: 1rem;
            font-weight: 700;
            color: var(--text);
            overflow-wrap: anywhere;
        }

        .cyber-badge, .cyber-chip {
            display: inline-flex;
            align-items: center;
            border-radius: 4px;
            font-size: 0.75rem;
            font-weight: 700;
            padding: 2px 8px;
            border: 1px solid var(--border);
            font-family: 'IBM Plex Mono', monospace;
            line-height: 1.45;
            width: fit-content;
            white-space: nowrap;
            word-break: normal;
            overflow-wrap: normal;
            flex: 0 0 auto;
        }

        .cyber-chip {
            margin: 0.15rem 0.25rem 0.15rem 0;
            color: var(--text);
            background: rgba(255, 255, 255, 0.03);
        }

        .safe { color: var(--green) !important; border-color: rgba(34, 197, 94, 0.35) !important; background: rgba(34, 197, 94, 0.09) !important; }
        .warning { color: var(--yellow) !important; border-color: rgba(234, 179, 8, 0.35) !important; background: rgba(234, 179, 8, 0.09) !important; }
        .high { color: var(--orange) !important; border-color: rgba(249, 115, 22, 0.35) !important; background: rgba(249, 115, 22, 0.09) !important; }
        .critical,
        .danger { color: var(--red) !important; border-color: rgba(239, 68, 68, 0.35) !important; background: rgba(239, 68, 68, 0.09) !important; }
        .neutral { color: var(--muted) !important; border-color: var(--border) !important; background: rgba(100, 116, 139, 0.08) !important; }

        .scope-pill {
            margin: 0.35rem 0;
            display: block;
            width: fit-content;
        }

        .quote-block {
            border-left: 3px solid var(--cyan);
            background: rgba(0, 212, 255, 0.04);
            padding: 0.85rem 1rem;
            color: var(--text);
            border-radius: 0 6px 6px 0;
            margin-top: 0.9rem;
        }

        .cyber-table {
            width: 100%;
            border-collapse: separate;
            border-spacing: 0;
            background: var(--surface);
            border: 1px solid var(--border);
            border-radius: 6px;
            overflow: hidden;
            box-shadow: 0 0 0 1px #1e2736;
        }

        .cyber-table th {
            color: var(--muted);
            text-transform: uppercase;
            letter-spacing: 0.12em;
            font-size: 0.65rem;
            font-weight: 700;
            background: #0f141d;
            padding: 0.75rem;
            text-align: left;
            border-bottom: 1px solid var(--border);
        }

        .cyber-table td {
            color: var(--text);
            padding: 0.75rem;
            border-bottom: 1px solid rgba(30, 39, 54, 0.72);
            vertical-align: top;
            font-size: 0.78rem;
            overflow-wrap: anywhere;
        }

        .cyber-table tr:last-child td {
            border-bottom: none;
        }

        .score-track {
            height: 6px;
            width: 100%;
            background: #0a0d12;
            border: 1px solid var(--border);
            border-radius: 999px;
            overflow: hidden;
            margin-top: 0.35rem;
        }

        .score-fill {
            height: 100%;
            border-radius: 999px;
        }

        .score-fill.safe { background: var(--green) !important; }
        .score-fill.warning { background: var(--yellow) !important; }
        .score-fill.high { background: var(--orange) !important; }
        .score-fill.critical,
        .score-fill.danger { background: var(--red) !important; }

        div[data-testid="stTabs"] [role="tablist"] {
            gap: 0.35rem;
            border-bottom: 1px solid var(--border);
        }

        div[data-testid="stTabs"] [role="tab"] {
            background: transparent !important;
            color: var(--muted) !important;
            border-radius: 0 !important;
            font-family: 'IBM Plex Mono', monospace;
            font-size: 0.78rem;
            letter-spacing: 0.06em;
            padding: 0.7rem 0.95rem;
        }

        div[data-testid="stTabs"] [aria-selected="true"] {
            color: var(--cyan) !important;
            border-bottom: 2px solid var(--cyan) !important;
        }

        div[data-testid="stExpander"] details summary {
            color: var(--text) !important;
            font-family: 'IBM Plex Mono', monospace;
            text-transform: uppercase;
            letter-spacing: 0.08em;
        }

        div[data-testid="stRadio"] label, div[data-testid="stSelectbox"] label,
        div[data-testid="stTextInput"] label, div[data-testid="stFileUploader"] label,
        div[data-testid="stMultiSelect"] label {
            color: var(--muted) !important;
            text-transform: uppercase;
            letter-spacing: 0.12em;
            font-size: 0.68rem;
            font-weight: 700;
        }

        div[role="radiogroup"] label {
            background: var(--surface-2);
            border: 1px solid var(--border);
            border-radius: 999px;
            padding: 0.3rem 0.75rem;
            margin-right: 0.35rem;
        }

        input, textarea, div[data-baseweb="select"] > div, div[data-baseweb="base-input"] {
            background: #0f141d !important;
            color: var(--text) !important;
            border-color: var(--border) !important;
            border-radius: 6px !important;
        }

        input:focus, textarea:focus {
            border-color: var(--cyan) !important;
            box-shadow: 0 0 0 1px rgba(0, 212, 255, 0.25) !important;
        }

        button[kind="primary"], div[data-testid="stButton"] button {
            width: 100%;
            background: rgba(0, 212, 255, 0.1) !important;
            color: var(--cyan) !important;
            border: 1px solid rgba(0, 212, 255, 0.55) !important;
            border-radius: 999px !important;
            font-family: 'IBM Plex Mono', monospace !important;
            font-weight: 700 !important;
            letter-spacing: 0.08em;
            box-shadow: 0 0 20px rgba(0, 212, 255, 0.12);
        }

        div[data-testid="stButton"] button:hover, div[data-testid="stDownloadButton"] button:hover {
            border-color: var(--cyan) !important;
            box-shadow: 0 0 28px rgba(0, 212, 255, 0.22);
        }

        div[data-testid="stDownloadButton"] button {
            background: var(--surface-2) !important;
            color: var(--text) !important;
            border: 1px solid var(--border) !important;
            border-radius: 999px !important;
        }

        div[data-testid="stAlert"] {
            background: var(--surface) !important;
            border: 1px solid var(--border) !important;
            color: var(--text) !important;
        }

        .stMarkdown, .stText, .stCaption, p, li {
            color: var(--text);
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
        analyst_notes_module,
        nist_mapping_module,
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
    for key in (
        "last_assessment",
        "last_report",
        "last_model_path",
        "assessment_schema_version",
        "ai_summary",
        "ai_summary_report_hash",
    ):
        st.session_state.pop(key, None)


def load_nvidia_api_key() -> str | None:
    # 1. Try streamlit secrets
    try:
        if "NVIDIA_API_KEY" in st.secrets:
            return st.secrets["NVIDIA_API_KEY"]
    except Exception:
        pass

    # 2. Try environment variables
    import os
    if os.environ.get("NVIDIA_API_KEY"):
        return os.environ.get("NVIDIA_API_KEY")

    # 3. Try reading .env file manually
    env_path = Path(".env")
    if env_path.exists():
        try:
            for line in env_path.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    if k.strip() == "NVIDIA_API_KEY":
                        return v.strip().strip("'\"")
        except Exception:
            pass

    return None


def call_nvidia_nim_api(report_markdown: str, api_key: str) -> str:
    import requests
    invoke_url = "https://integrate.api.nvidia.com/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }
    
    primary_model = "mistralai/ministral-14b-instruct-2512"
    fallback_model = "mistralai/mistral-large-3-675b-instruct-2512"
    
    payload = {
        "model": primary_model,
        "messages": [
            {
                "role": "system",
                "content": (
                    "You are a security analyst assistant. Given an AI model security onboarding assessment report, "
                    "write a concise executive summary (5-8 sentences) covering: what the model is and who published it, "
                    "the onboarding decision and why, the most critical findings, and what must be resolved before "
                    "production use. Be direct, plain English, no bullet points."
                )
            },
            {
                "role": "user",
                "content": report_markdown
            }
        ],
        "max_tokens": 2048,
        "temperature": 0.15,
        "stream": False
    }
    
    try:
        # Try primary model (ministral-14b-instruct-2512) with 30-second timeout
        response = requests.post(invoke_url, headers=headers, json=payload, timeout=30)
        if response.status_code == 200:
            return response.json()["choices"][0]["message"]["content"]
        else:
            raise ValueError(f"Status {response.status_code}: {response.text}")
    except Exception as primary_error:
        print(f"Primary model {primary_model} failed/timed out: {primary_error}")
        # Try fallback model (mistral-large-3-675b) with 15-second timeout
        payload["model"] = fallback_model
        try:
            response = requests.post(invoke_url, headers=headers, json=payload, timeout=15)
            if response.status_code == 200:
                return response.json()["choices"][0]["message"]["content"]
            else:
                raise ValueError(f"Status {response.status_code}: {response.text}")
        except Exception as fallback_error:
            raise ValueError(
                f"Both primary model ({primary_error}) and fallback model ({fallback_error}) failed."
            )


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


def _report_signature(report_markdown: str) -> str:
    return hashlib.sha256(report_markdown.encode("utf-8")).hexdigest()


def _sync_ai_summary_state(report_markdown: str) -> str:
    report_signature = _report_signature(report_markdown)
    current_signature = st.session_state.get("ai_summary_report_hash")

    if current_signature != report_signature:
        st.session_state.pop("ai_summary", None)

    st.session_state["ai_summary_report_hash"] = report_signature
    return report_signature


def _html(value: object) -> str:
    return html.escape("" if value is None else str(value))


def _risk_class(value: object) -> str:
    lowered = str(value).lower()
    if not lowered or lowered == "none":
        return "neutral"

    if "confidence" in lowered:
        if "high" in lowered or "strong" in lowered or "good" in lowered:
            return "safe"
        if "medium" in lowered or "moderate" in lowered:
            return "warning"
        if "low" in lowered or "weak" in lowered:
            return "critical"

    if "critical" in lowered or "reject" in lowered or "fail" in lowered or "poor" in lowered or "severe" in lowered:
        return "critical"
    if "high" in lowered or "warning" in lowered or "elevated" in lowered:
        return "high"
    if "medium" in lowered or "condition" in lowered or "review" in lowered or "unknown" in lowered or "fair" in lowered or "partial" in lowered or "moderate" in lowered:
        return "warning"
    if "low" in lowered or "pass" in lowered or "approved" in lowered or "trusted" in lowered or "excellent" in lowered or "good" in lowered or "secure" in lowered or "safe" in lowered or "strong" in lowered or "present" in lowered:
        return "safe"
    return "neutral"


def _percent_class(value: int | float) -> str:
    if value >= 80:
        return "safe"
    if value >= 50:
        return "warning"
    if value >= 25:
        return "high"
    return "critical"


def _severity_rank(check: dict) -> int:
    return {"HIGH": 0, "MEDIUM": 1, "LOW": 2}.get(check.get("severity", "LOW"), 3)


def _summary_box(label: str, value: object) -> str:
    return (
        '<div class="summary-box">'
        f'<div class="summary-label">{label}</div>'
        f'<div class="summary-value">{value}</div>'
        "</div>"
    )


def _badge(value: object, variant: str | None = None) -> str:
    badge_variant = variant or _risk_class(value)
    return f'<span class="cyber-badge {badge_variant}">{_html(value)}</span>'


def _chip(value: object, variant: str = "neutral") -> str:
    return f'<span class="cyber-chip {variant}">{_html(value)}</span>'


def _section(label: str) -> None:
    st.markdown(f'<div class="section-title">{_html(label)}</div>', unsafe_allow_html=True)


def _card(label: str, value: object, variant: str = "neutral", detail: object | None = None) -> str:
    detail_html = f'<div class="card-detail">{_html(detail)}</div>' if detail is not None else ""
    return (
        f'<div class="cyber-card accent-{variant}">'
        f'<div class="card-label">{_html(label)}</div>'
        f'<div class="card-value">{_html(value)}</div>'
        f"{detail_html}"
        "</div>"
    )


def _progress_bar(value: int | float, variant: str | None = None) -> str:
    width = max(0, min(100, int(value)))
    bar_variant = variant or _percent_class(width)
    return (
        '<div class="score-track">'
        f'<div class="score-fill {bar_variant}" style="width:{width}%"></div>'
        "</div>"
    )


def _html_table(headers: list[str], rows: Sequence[Sequence[object]]) -> str:
    header_html = "".join(f"<th>{_html(header)}</th>" for header in headers)
    row_html = []
    for row in rows:
        cells = "".join(f"<td>{cell}</td>" for cell in row)
        row_html.append(f"<tr>{cells}</tr>")
    return (
        '<table class="cyber-table">'
        f"<thead><tr>{header_html}</tr></thead>"
        f"<tbody>{''.join(row_html)}</tbody>"
        "</table>"
    )


def render_summary(assessment: dict) -> None:
    risk = assessment["risk"]
    metadata = assessment["metadata"]
    completeness = assessment["metadata_completeness"]
    confidence = assessment["confidence"]
    decision = assessment["decision"]
    source = assessment["source_analysis"]
    readiness = completeness.get("governance_readiness", {})

    col1, col2, col3, col4 = st.columns(4)
    col1.markdown(_card("Model", metadata.get("model_name") or "Unknown", "safe"), unsafe_allow_html=True)
    col2.markdown(_card("Decision", decision["decision"], _risk_class(decision["decision"])), unsafe_allow_html=True)
    col3.markdown(_card("Onboarding Risk", risk["overall_level"], _risk_class(risk["overall_level"])), unsafe_allow_html=True)
    col4.markdown(_card("Governance Readiness", readiness.get("level", "Unknown"), _risk_class(readiness.get("level", ""))), unsafe_allow_html=True)

    st.markdown(
        " ".join(
            [
                _chip(confidence["level"], _risk_class(confidence["level"])),
                _chip(metadata.get("detected_model_type") or "Unknown", "neutral"),
                _chip(f"Source: {source['classification']}", _risk_class(source["classification"])),
                _chip(f"Publisher: {source.get('publisher_reputation', 'Unknown Publisher')}", _risk_class(source.get("publisher_reputation", ""))),
            ]
        ),
        unsafe_allow_html=True,
    )


def render_overview(assessment: dict, report_markdown: str) -> None:
    metadata = assessment["metadata"]
    risk = assessment["risk"]
    completeness = assessment["metadata_completeness"]
    confidence = assessment["confidence"]
    decision = assessment["decision"]
    source = assessment["source_analysis"]
    readiness = completeness.get("governance_readiness", {})

    _section("Executive Summary")
    col1, col2, col3 = st.columns(3)
    col1.markdown(_card("Final Decision", decision["decision"], _risk_class(decision["decision"])), unsafe_allow_html=True)
    col2.markdown(
        _card("Onboarding Risk", risk["overall_level"], _risk_class(risk["overall_level"]), f"Score {risk['overall_score']}"),
        unsafe_allow_html=True,
    )
    col3.markdown(
        _card("Assessment Confidence", confidence["level"], _risk_class(confidence["level"]), f"{confidence['score']}%"),
        unsafe_allow_html=True,
    )

    st.markdown(f'<div class="quote-block">{_html(decision["rationale"])}</div>', unsafe_allow_html=True)

    _section("AI Executive Summary (Mistral Large)")
    api_key = load_nvidia_api_key()
    if not api_key:
        st.warning("NVIDIA_API_KEY is not configured in st.secrets, .env, or environment variables.")
    else:
        report_signature = _sync_ai_summary_state(report_markdown)
        summary_generated_for_report = (
            st.session_state.get("ai_summary_report_hash") == report_signature
            and "ai_summary" in st.session_state
        )
        col_btn, _ = st.columns([1, 2])
        with col_btn:
            if st.button("Generate AI Summary", key="btn_generate_ai_summary", disabled=summary_generated_for_report):
                with st.spinner("Generating AI Summary..."):
                    try:
                        summary = call_nvidia_nim_api(report_markdown, api_key)
                        st.session_state["ai_summary"] = summary
                        st.session_state["ai_summary_report_hash"] = report_signature
                    except Exception as e:
                        st.error(f"Error generating AI Summary: {e}")
        if summary_generated_for_report:
            st.caption("AI summary already generated for this report.")
        
        if "ai_summary" in st.session_state:
            st.markdown(
                f'<div class="quote-block" style="border-left-color: var(--cyan); background: rgba(0, 212, 255, 0.04);">'
                f'{st.session_state["ai_summary"]}'
                f'</div>',
                unsafe_allow_html=True
            )

    _section("Model Snapshot")
    left, right = st.columns(2)
    with left:
        st.markdown(f'<p class="detail-line"><strong>Name:</strong> {metadata.get("model_name") or "Unknown"}</p>', unsafe_allow_html=True)
        st.markdown(f'<p class="detail-line"><strong>Type:</strong> {metadata.get("detected_model_type") or "Unknown"}</p>', unsafe_allow_html=True)
        st.markdown(f'<p class="detail-line"><strong>Version:</strong> {metadata.get("version") or "Unknown"}</p>', unsafe_allow_html=True)
        st.markdown(f'<p class="detail-line"><strong>Owner:</strong> {metadata.get("owner") or "Unknown"}</p>', unsafe_allow_html=True)
    with right:
        st.markdown(f'<p class="detail-line"><strong>Source Class:</strong> {source.get("classification") or "Unknown"}</p>', unsafe_allow_html=True)
        st.markdown(f'<p class="detail-line"><strong>Source Confidence:</strong> {source.get("source_confidence") or "Low"}</p>', unsafe_allow_html=True)
        verification = source.get("verification", {})
        if verification:
            status = verification.get("status", "Unknown")
            if verification.get("reachable"):
                variant = "safe"
            elif "Skipped" in status or "offline" in status.lower():
                variant = "neutral"
            else:
                variant = "danger"
            verify_badge = _badge(status, variant)
            st.markdown(f'<p class="detail-line"><strong>Source Verification:</strong> {verify_badge}</p>', unsafe_allow_html=True)
        st.markdown(f'<p class="detail-line"><strong>Publisher Reputation:</strong> {source.get("publisher_reputation") or "Unknown Publisher"}</p>', unsafe_allow_html=True)
        st.markdown(f'<p class="detail-line"><strong>Publisher:</strong> {source.get("publisher") or "Unknown"}</p>', unsafe_allow_html=True)
        st.markdown(f'<p class="detail-line"><strong>License:</strong> {metadata.get("license") or "Unknown"}</p>', unsafe_allow_html=True)

    _section("Assessment Scope")
    scope_left, scope_right = st.columns(2)
    with scope_left:
        st.markdown("**Evaluated**")
        st.markdown(
            "".join(_chip(f"CHECK {item}", "safe").replace("cyber-chip", "cyber-chip scope-pill") for item in [
                "Governance",
                "Documentation",
                "Supply Chain",
                "Security Artifacts",
            ]),
            unsafe_allow_html=True,
        )
    with scope_right:
        st.markdown("**Not Evaluated**")
        st.markdown(
            "".join(_chip(f"LOCK {item}", "neutral").replace("cyber-chip", "cyber-chip scope-pill") for item in [
                "Model Safety",
                "Hallucination Risk",
                "Prompt Injection Resistance",
                "Bias",
                "Adversarial Robustness",
                "Data Leakage Risk",
            ]),
            unsafe_allow_html=True,
        )
    st.markdown(
        '<div class="quote-block">This onboarding assessment evaluates model package readiness and governance evidence. It is not a full model safety, robustness, or behavioral evaluation.</div>',
        unsafe_allow_html=True,
    )

    _section("Analyst Notes")
    for note in assessment.get("analyst_notes", []):
        st.markdown(f'<div class="detail-line">{_html(note)}</div>', unsafe_allow_html=True)

    _section("NIST AI RMF Alignment")
    nist_mapping = assessment.get("nist_ai_rmf", {})
    nist_rows = [
        [
            _html(function_name),
            _badge(item.get("status", "Partial"), _risk_class(item.get("status", "Partial"))),
            _html(item.get("evidence", "No evidence available.")),
        ]
        for function_name, item in nist_mapping.items()
    ]
    if nist_rows:
        st.markdown(_html_table(["Function", "Status", "Evidence"], nist_rows), unsafe_allow_html=True)

    _section("Risk By Domain")
    rows = [
        [
            _html(domain),
            _badge(risk["domain_levels"].get(domain, "Low")),
            f"{_html(score)}{_progress_bar(min(score * 10, 100), _risk_class(risk['domain_levels'].get(domain, 'Low')))}",
        ]
        for domain, score in risk["domain_scores"].items()
    ]
    st.markdown(_html_table(["Domain", "Level", "Score"], rows), unsafe_allow_html=True)

    render_governance_readiness(assessment)
    render_completeness(assessment)


def render_governance_readiness(assessment: dict) -> None:
    readiness = assessment["metadata_completeness"].get("governance_readiness", {})
    fields = readiness.get("fields", {})

    _section("Critical Governance Fields")
    cols = st.columns(5)
    for index, field in enumerate(["Owner", "License", "Source", "Repository", "Provenance"]):
        present = fields.get(field, False)
        cols[index].markdown(
            _card(field, "Present" if present else "Missing", "safe" if present else "danger"),
            unsafe_allow_html=True,
        )

    st.markdown(
        _card(
            "Governance Readiness",
            readiness.get("level", "Unknown"),
            _risk_class(readiness.get("level", "")),
            ", ".join(readiness.get("warnings", [])) or "No critical governance warnings",
        ),
        unsafe_allow_html=True,
    )


def render_completeness(assessment: dict) -> None:
    completeness = assessment["metadata_completeness"]
    groups = completeness.get("groups") or completeness.get("tiers", {})

    _section("Metadata Completeness")
    if not groups:
        st.markdown(
            _card("Overall", f"{completeness.get('percentage', 0)}%", _percent_class(completeness.get("percentage", 0))),
            unsafe_allow_html=True,
        )
        return

    cols = st.columns(5)
    group_order = ["Critical Governance", "Important", "Supporting", "Informational"]
    for index, group_name in enumerate(group_order):
        group = groups.get(group_name, {})
        cols[index].markdown(
            _card(
                group.get("label", group_name),
                f"{group.get('percentage', 0)}%",
                _percent_class(group.get("percentage", 0)),
                f"{group.get('earned_weight', 0)}/{group.get('total_weight', 0)} weighted points | {len(group.get('missing_fields', []))} missing",
            ),
            unsafe_allow_html=True,
        )
    cols[4].markdown(
        _card("Overall", f"{completeness.get('percentage', 0)}%", _percent_class(completeness.get("percentage", 0))),
        unsafe_allow_html=True,
    )


def render_checklist(assessment: dict) -> None:
    checks = sorted(assessment["checks"], key=lambda check: (not check["passed"], _severity_rank(check), check["category"]))
    passed_count = sum(1 for check in checks if check["passed"])
    failed_count = len(checks) - passed_count

    col1, col2, col3 = st.columns(3)
    col1.markdown(_card("Passed", passed_count, "safe"), unsafe_allow_html=True)
    col2.markdown(_card("Failed", failed_count, "danger" if failed_count else "safe"), unsafe_allow_html=True)
    col3.markdown(_card("Total Checks", len(checks), "neutral"), unsafe_allow_html=True)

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

    rows = [
        [
            _badge(_status_text(check["passed"]), "safe" if check["passed"] else "danger"),
            _html(check["category"]),
            _html(check["label"]),
            _badge(check["severity"], _risk_class(check["severity"])),
            _html(check.get("evidence") or "Not available"),
        ]
        for check in filtered_checks
    ]
    st.markdown(_html_table(["Status", "Category", "Check", "Severity", "Evidence"], rows), unsafe_allow_html=True)


def render_findings_with_evidence(assessment: dict) -> None:
    failed_checks = [check for check in assessment["checks"] if check["status"] == "FAIL"]
    if not failed_checks:
        st.success("No open findings were identified.")
        return

    for check in failed_checks:
        title = f"{check['category']} - {check['finding']} ({check['severity']})"
        with st.expander(title, expanded=check["severity"] == "HIGH"):
            st.markdown(f"**Requirement:** {check['label']}")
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

    _section("Sources Inspected")
    st.markdown(
        " ".join(_chip(source, "neutral") for source in discovery.get("metadata_sources", []))
        or _chip("No metadata sources detected", "danger"),
        unsafe_allow_html=True,
    )

    _section("Metadata Conflicts")
    conflicts = discovery.get("conflicts", [])
    if conflicts:
        conflict_rows = [
            [
                _html(conflict["field"]),
                _html(conflict["winning_value"]),
                _html(conflict["winning_source"]),
                _html(conflict["conflicting_value"]),
                _html(conflict["conflicting_source"]),
            ]
            for conflict in conflicts
        ]
        st.markdown(_html_table(["Field", "Winning Value", "Winning Source", "Conflicting Value", "Conflicting Source"], conflict_rows), unsafe_allow_html=True)
    else:
        st.markdown(_chip("No metadata conflicts detected", "safe"), unsafe_allow_html=True)

    _section("Normalized Metadata Evidence")
    if not field_sources:
        st.warning("No normalized metadata fields were discovered.")
        return

    rows = [
        [
            _html(field.replace("_", " ").title()),
            _html(", ".join(str(item) for item in metadata.get(field, [])) if isinstance(metadata.get(field), list) else metadata.get(field)),
            _badge(field_confidence.get(field, "Low"), _risk_class(field_confidence.get(field, "Low"))),
            _html(source),
            _html(field_evidence.get(field, "Not available")),
        ]
        for field, source in sorted(field_sources.items())
    ]
    st.markdown(_html_table(["Field", "Value", "Confidence", "Source", "Evidence"], rows), unsafe_allow_html=True)

    _section("Model Type Detection")
    model_type = discovery.get("model_type", {})
    mt_left, mt_right = st.columns(2)
    mt_left.markdown(
        _card("Detected Type", model_type.get("type", metadata.get("detected_model_type", "Unknown")), "safe"),
        unsafe_allow_html=True,
    )
    mt_right.markdown(
        _card("Confidence", model_type.get("confidence", metadata.get("model_type_confidence", "Low")), _risk_class(model_type.get("confidence", "Low"))),
        unsafe_allow_html=True,
    )
    st.markdown(
        " ".join(_chip(item, "neutral") for item in model_type.get("evidence", metadata.get("model_type_evidence", []))),
        unsafe_allow_html=True,
    )


def render_file_inventory(assessment: dict) -> None:
    files = assessment["scan"].get("files", [])
    if not files:
        st.warning("No files were detected in the selected model folder.")
        return

    rows = [
        [
            _html(file.get("relative_path", file["name"])),
            _html(file["extension"] or "(none)"),
            _html(file["size_bytes"]),
            f'<span class="mono">{_html(file["sha256"])}</span>',
            _badge("YES" if file.get("is_model_artifact", False) else "NO", "safe" if file.get("is_model_artifact", False) else "neutral"),
            _badge("YES" if file.get("is_model_artifact_manifest", False) else "NO", "safe" if file.get("is_model_artifact_manifest", False) else "neutral"),
            _badge("YES" if file.get("is_security_relevant", False) else "NO", "danger" if file.get("is_security_relevant", False) else "safe"),
        ]
        for file in files
    ]
    st.markdown(
        _html_table(["File", "Ext", "Size", "SHA256", "Artifact", "Manifest", "Security Relevant"], rows),
        unsafe_allow_html=True,
    )


def main() -> None:
    st.set_page_config(page_title="AI Model Security Assessment", layout="wide")
    apply_page_styles()

    st.markdown(
        f"""
        <div class="cyber-topbar">
            <div>
                <div class="cyber-title">AI MODEL SECURITY ASSESSMENT</div>
                <div class="cyber-subtitle">Local-first onboarding review for governance, documentation, supply chain, and security artifacts.</div>
                <div class="cyber-subtitle">Assessment engine: <span class="mono">{ASSESSMENT_SCHEMA_VERSION}</span></div>
            </div>
            <div class="deploy-pill">DEPLOY</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    model_folders = find_model_folders(MODEL_LIBRARY)
    model_path = None

    with st.expander("Model Source Panel", expanded=True):
        source_mode = st.radio(
            "Model source",
            ["Sample Library", "Upload Package", "Local Path"],
            horizontal=True,
        )

        if source_mode == "Sample Library" and model_folders:
            selected_model = st.selectbox(
                "Model ticker",
                options=model_folders,
                format_func=lambda path: path.name,
            )
            model_path = Path(st.text_input("Selected path", value=str(selected_model)))
        elif source_mode == "Sample Library":
            st.warning("No model folders found in sample_models.")
            model_path = Path(st.text_input("Selected path", value=str(MODEL_LIBRARY / "Sample1")))
        elif source_mode == "Upload Package":
            uploaded_package = st.file_uploader("Upload model folder package", type=["zip"])
            if uploaded_package:
                try:
                    model_path = prepare_uploaded_model(uploaded_package)
                    st.success(f"Prepared package: {model_path}")
                except (ValueError, zipfile.BadZipFile) as error:
                    st.error(str(error))
        else:
            model_path = Path(st.text_input("Selected path", value=str(MODEL_LIBRARY / "Sample1")))

        verify_sources = st.checkbox(
            "Verify source URLs (performs live network calls to Hugging Face)",
            value=False,
            help="When enabled, the tool will verify that Hugging Face repository URLs exist and are reachable."
        )

        _invalidate_stale_assessment(model_path)
        run_disabled = model_path is None

        col_run, col_clear = st.columns([3, 1])

        if col_run.button("Get Assessment", type="primary", disabled=run_disabled):
            folder = Path(model_path) if model_path else None
            if folder is None or not folder.exists() or not folder.is_dir():
                st.error("Model folder does not exist.")
            elif not _has_model_files(folder):
                st.error("Model folder does not contain files to analyze.")
            else:
                _reload_assessment_modules()
                assessment = assessment_main.assess_model(folder, verify_sources=verify_sources)
                report = report_generator_module.generate_markdown_report(assessment)
                st.session_state["last_assessment"] = assessment
                st.session_state["last_report"] = report
                st.session_state["last_model_path"] = str(folder.resolve())
                st.session_state["assessment_schema_version"] = ASSESSMENT_SCHEMA_VERSION

        if col_clear.button("Clear"):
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
            render_overview(assessment, report)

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
