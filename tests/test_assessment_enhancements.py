from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from modules.file_scanner import scan_model_folder
from modules.completeness import calculate_metadata_completeness
from modules.decision_engine import determine_onboarding_decision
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


class WeightedCompletenessTests(unittest.TestCase):
    def test_missing_owner_license_and_provenance_lower_score(self) -> None:
        completeness = calculate_metadata_completeness(
            {
                "model_name": "CustomerGPT",
                "version": "1.2",
                "architecture": "transformer",
                "intended_use": "customer support response generation",
                "description": "Drafts support responses.",
                "source": "internal-ai-lab/customer-gpt",
                "detected_model_type": "Large Language Model",
                "documentation": {},
                "raw": {"config": {"task": "text generation"}},
            }
        )

        self.assertLess(completeness["percentage"], 70)
        self.assertEqual(completeness["governance_readiness"]["level"], "Poor")
        self.assertIn("Owner", completeness["governance_readiness"]["critical_missing"])
        self.assertIn("License", completeness["governance_readiness"]["critical_missing"])

    def test_complete_governance_fields_are_excellent(self) -> None:
        completeness = calculate_metadata_completeness(
            {
                "owner": "security-team",
                "license": "apache-2.0",
                "source": "https://huggingface.co/microsoft/phi-4",
                "repository": "https://huggingface.co/microsoft/phi-4",
                "provenance": "documented",
                "documentation": {},
            }
        )

        self.assertEqual(completeness["governance_readiness"]["level"], "Excellent")
        self.assertTrue(completeness["governance_readiness"]["eligible_for_approval"])


class GovernanceGatingTests(unittest.TestCase):
    def test_owner_and_license_missing_requires_security_review(self) -> None:
        completeness = calculate_metadata_completeness(
            {
                "source": "internal-ai-lab/customer-gpt",
                "repository": "internal-ai-lab/customer-gpt",
                "documentation": {},
            }
        )
        decision = determine_onboarding_decision(
            checks=[],
            risk={"overall_level": "Low"},
            completeness=completeness,
            confidence={"level": "High Confidence"},
            source_analysis={"trust_level": "Trusted", "classification": "Internal"},
        )

        self.assertEqual(decision["decision"], "Requires Security Review")

    def test_owner_license_and_source_missing_rejects(self) -> None:
        completeness = calculate_metadata_completeness({"documentation": {}})
        decision = determine_onboarding_decision(
            checks=[],
            risk={"overall_level": "Low"},
            completeness=completeness,
            confidence={"level": "High Confidence"},
            source_analysis={"trust_level": "Unknown", "classification": "Unknown"},
        )

        self.assertEqual(decision["decision"], "Rejected")


if __name__ == "__main__":
    unittest.main()
