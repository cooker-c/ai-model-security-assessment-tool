from __future__ import annotations

from pathlib import Path

import streamlit as st

from main import assess_model
from modules.report_generator import generate_markdown_report


MODEL_LIBRARY = Path("sample_models")


def find_model_folders(library_path: Path) -> list[Path]:
    if not library_path.exists() or not library_path.is_dir():
        return []
    return sorted(path for path in library_path.iterdir() if path.is_dir())


st.set_page_config(page_title="AI Model Security Assessment", layout="wide")

st.title("AI Model Security Assessment")
st.caption("Local-first model governance review for metadata, documentation, ownership, and licensing.")

model_folders = find_model_folders(MODEL_LIBRARY)

if model_folders:
    selected_model = st.selectbox(
        "Model folder",
        options=model_folders,
        format_func=lambda path: path.name,
    )
    model_path = st.text_input("Selected path", value=str(selected_model))
else:
    st.warning("No model folders found in sample_models.")
    model_path = st.text_input("Model folder path", value=str(MODEL_LIBRARY / "Sample1"))

if st.button("Run assessment", type="primary"):
    folder = Path(model_path)
    if not folder.exists() or not folder.is_dir():
        st.error("Model folder does not exist.")
    else:
        assessment = assess_model(folder)
        report = generate_markdown_report(assessment)
        risk = assessment["risk"]
        metadata = assessment["metadata"]

        col1, col2, col3 = st.columns(3)
        col1.metric("Model", metadata.get("model_name") or "Unknown")
        col2.metric("Version", metadata.get("version") or "Unknown")
        col3.metric("Risk", risk["level"])

        st.markdown(report)
        st.download_button(
            "Download Markdown Report",
            data=report,
            file_name="model_security_assessment_report.md",
            mime="text/markdown",
        )
