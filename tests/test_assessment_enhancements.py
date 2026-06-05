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


class RecursiveScanningTests(unittest.TestCase):
    """Fix 1: file_scanner should find dangerous files in subdirectories."""

    def test_finds_pickle_in_subdirectory(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            folder = Path(tmpdir)
            (folder / "config.json").write_text("{}", encoding="utf-8")
            sub = folder / "nested"
            sub.mkdir()
            (sub / "weights.pkl").write_text("fake", encoding="utf-8")

            scan = scan_model_folder(folder)
            flagged = scan["security_artifacts"]["pickle_files"]
            self.assertEqual(len(flagged), 1)
            self.assertIn("nested", flagged[0]["relative_path"])

    def test_respects_max_depth(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            folder = Path(tmpdir)
            (folder / "config.json").write_text("{}", encoding="utf-8")
            deep = folder / "a" / "b" / "c" / "d"
            deep.mkdir(parents=True)
            (deep / "evil.exe").write_text("fake", encoding="utf-8")

            scan = scan_model_folder(folder, max_depth=2)
            flagged = scan["security_artifacts"]["executable_files"]
            self.assertEqual(len(flagged), 0, "File beyond max_depth should be skipped")

    def test_relative_path_present(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            folder = Path(tmpdir)
            (folder / "model.bin").write_text("fake", encoding="utf-8")

            scan = scan_model_folder(folder)
            self.assertEqual(scan["files"][0]["relative_path"], "model.bin")


class YamlFrontMatterTests(unittest.TestCase):
    """Fix 2: YAML front matter with list values should be parsed correctly."""

    def test_parses_list_tags(self) -> None:
        from modules.metadata_discovery import _parse_yaml_front_matter

        text = "---\nlicense: mit\ntags:\n  - llm\n  - chat\npipeline_tag: text-generation\n---\n# Model\n"
        result = _parse_yaml_front_matter(text)
        self.assertEqual(result["license"], "mit")
        self.assertEqual(result["pipeline_tag"], "text-generation")
        self.assertIn("llm", result["tags"])
        self.assertIn("chat", result["tags"])

    def test_parses_inline_list(self) -> None:
        from modules.metadata_discovery import _parse_yaml_front_matter

        text = "---\ntags: [alpha, beta]\nlicense: apache-2.0\n---\n"
        result = _parse_yaml_front_matter(text)
        self.assertEqual(result["license"], "apache-2.0")
        self.assertIn("alpha", result["tags"])

    def test_handles_no_closing_delimiter(self) -> None:
        from modules.metadata_discovery import _parse_yaml_front_matter

        text = "---\nlicense: mit\nNo closing delimiter here\n"
        result = _parse_yaml_front_matter(text)
        self.assertEqual(result, {})


class JsonOutputTests(unittest.TestCase):
    """Fix 3: main.py should support --format json and exit codes."""

    def test_serialize_assessment_handles_paths(self) -> None:
        from main import _serialize_assessment

        data = {"folder": Path("sample_models/Sample1"), "tags": {"a", "b"}}
        result = _serialize_assessment(data)
        self.assertIsInstance(result["folder"], str)
        self.assertIsInstance(result["tags"], list)

    def test_rejected_model_returns_exit_code_1(self) -> None:
        import subprocess

        result = subprocess.run(
            ["python", "main.py", "sample_models/Sample1", "--format", "json"],
            capture_output=True,
            text=True,
        )
        # Sample1 returns "Requires Security Review" -> exit code 2
        self.assertEqual(result.returncode, 2)


class MetadataConflictTests(unittest.TestCase):
    """Fix 4: conflict detection should flag divergent metadata values."""

    def test_detects_conflicting_owner(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            folder = Path(tmpdir)
            (folder / "metadata.json").write_text(
                '{"owner": "Google"}', encoding="utf-8"
            )
            (folder / "README.md").write_text(
                "---\nlicense: mit\n---\n# Test\n\n- **Developed by:** Anonymous\n",
                encoding="utf-8",
            )

            scan = scan_model_folder(folder)
            metadata = discover_model_metadata(folder, scan)
            conflicts = metadata.get("discovery", {}).get("conflicts", [])
            owner_conflicts = [c for c in conflicts if c["field"] == "owner"]
            self.assertGreater(len(owner_conflicts), 0, "Owner conflict should be detected")

    def test_no_conflicts_when_values_agree(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            folder = Path(tmpdir)
            (folder / "metadata.json").write_text(
                '{"owner": "google", "license": "apache-2.0"}',
                encoding="utf-8",
            )
            (folder / "README.md").write_text("# Test\n", encoding="utf-8")

            scan = scan_model_folder(folder)
            metadata = discover_model_metadata(folder, scan)
            conflicts = metadata.get("discovery", {}).get("conflicts", [])
            owner_conflicts = [c for c in conflicts if c["field"] == "owner"]
            self.assertEqual(len(owner_conflicts), 0)


if __name__ == "__main__":
    unittest.main()

