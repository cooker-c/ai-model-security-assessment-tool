from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from modules.file_scanner import scan_model_folder
from modules.metadata_discovery import discover_model_metadata
from modules.risk_engine import calculate_risk
from modules.source_classifier import classify_source


class SourceClassificationTests(unittest.TestCase):
    def test_classifies_known_trusted_publishers(self) -> None:
        for source in ["meta-llama", "Qwen", "https://huggingface.co/microsoft/phi-4"]:
            analysis = classify_source({"source": source})
            self.assertEqual(analysis["classification"], "Trusted")
            self.assertEqual(analysis["publisher_reputation"], "Trusted Organization")

    def test_classifies_internal_and_community_sources(self) -> None:
        internal = classify_source({"source": "internal-ai-lab/customer-gpt"})
        community = classify_source({"source": "mansonlee/customer-model"})

        self.assertEqual(internal["classification"], "Internal")
        self.assertEqual(internal["publisher_reputation"], "Internal Publisher")
        self.assertEqual(community["classification"], "Community")
        self.assertEqual(community["publisher_reputation"], "Community Publisher")

    def test_classifies_missing_source_as_unknown(self) -> None:
        analysis = classify_source({})
        self.assertEqual(analysis["classification"], "Unknown")
        self.assertEqual(analysis["publisher_reputation"], "Unknown Publisher")


class MetadataDiscoveryTests(unittest.TestCase):
    def test_detects_llm_from_transformer_generation_task(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            folder = Path(tmpdir)
            (folder / "config.json").write_text(
                '{"architecture": "transformer", "task": "text generation"}',
                encoding="utf-8",
            )
            (folder / "metadata.json").write_text(
                '{"source": "internal-ai-lab/customer-gpt"}',
                encoding="utf-8",
            )
            (folder / "README.md").write_text("# CustomerGPT\n", encoding="utf-8")
            (folder / "model.bin").write_text("placeholder", encoding="utf-8")

            scan = scan_model_folder(folder)
            metadata = discover_model_metadata(folder, scan)

            self.assertEqual(metadata["detected_model_type"], "Large Language Model")
            self.assertEqual(metadata["model_type_confidence"], "Medium")

    def test_discovers_provenance_from_base_model(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            folder = Path(tmpdir)
            (folder / "config.json").write_text(
                '{"base_model": "unsloth/Qwen2.5-7B"}',
                encoding="utf-8",
            )
            (folder / "README.md").write_text(
                "# Fine Tune\n\nFine-tuned from: unsloth/Qwen2.5-7B\n",
                encoding="utf-8",
            )

            scan = scan_model_folder(folder)
            metadata = discover_model_metadata(folder, scan)

            self.assertEqual(metadata["provenance_details"]["provenance"], "documented")
            self.assertEqual(metadata["provenance_details"]["source_model"], "unsloth/Qwen2.5-7B")
            self.assertEqual(metadata["provenance_details"]["provider"], "unsloth")


class RiskEngineTests(unittest.TestCase):
    def test_critical_findings_raise_overall_risk(self) -> None:
        risk = calculate_risk(
            [
                {
                    "status": "FAIL",
                    "category": "Security",
                    "severity": "CRITICAL",
                }
            ]
        )

        self.assertEqual(risk["overall_level"], "High")
        self.assertEqual(risk["domain_scores"]["Security"], 8)


if __name__ == "__main__":
    unittest.main()
