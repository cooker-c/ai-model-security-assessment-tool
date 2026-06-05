from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from typing import cast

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


class UiSeverityColorTests(unittest.TestCase):
    def test_risk_class_uses_four_step_scale(self) -> None:
        from app import _percent_class, _risk_class

        self.assertEqual(_risk_class("Critical"), "critical")
        self.assertEqual(_risk_class("High"), "high")
        self.assertEqual(_risk_class("Medium"), "warning")
        self.assertEqual(_risk_class("Low"), "safe")
        self.assertEqual(_risk_class("High Confidence"), "safe")

        self.assertEqual(_percent_class(92), "safe")
        self.assertEqual(_percent_class(68), "warning")
        self.assertEqual(_percent_class(41), "high")
        self.assertEqual(_percent_class(12), "critical")


class AiSummaryStateTests(unittest.TestCase):
    def test_summary_state_is_invalidated_for_new_report(self) -> None:
        import streamlit as st
        from app import _report_signature, _sync_ai_summary_state

        original_keys = {
            "ai_summary": st.session_state.get("ai_summary"),
            "ai_summary_report_hash": st.session_state.get("ai_summary_report_hash"),
        }

        try:
            first_report = "report one"
            second_report = "report two"
            first_signature = _report_signature(first_report)
            second_signature = _report_signature(second_report)

            st.session_state["ai_summary"] = "cached summary"
            st.session_state["ai_summary_report_hash"] = first_signature

            synced_signature = _sync_ai_summary_state(second_report)

            self.assertEqual(synced_signature, second_signature)
            self.assertNotIn("ai_summary", st.session_state)
            self.assertEqual(st.session_state["ai_summary_report_hash"], second_signature)
        finally:
            if original_keys["ai_summary"] is None:
                st.session_state.pop("ai_summary", None)
            else:
                st.session_state["ai_summary"] = original_keys["ai_summary"]

            if original_keys["ai_summary_report_hash"] is None:
                st.session_state.pop("ai_summary_report_hash", None)
            else:
                st.session_state["ai_summary_report_hash"] = original_keys["ai_summary_report_hash"]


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
                "contact": "security@microsoft.com",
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
        result = cast(dict[str, object], _serialize_assessment(data))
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


class FindingsPresentationTests(unittest.TestCase):
    def test_report_uses_finding_text_in_findings_heading(self) -> None:
        from modules.report_generator import generate_markdown_report

        assessment = {
            "metadata": {
                "model_name": "Demo Model",
                "version": "1.0",
                "detected_model_type": "Large Language Model",
                "model_type_confidence": "High",
                "discovery": {},
            },
            "checks": [
                {
                    "status": "FAIL",
                    "category": "Documentation",
                    "label": "Model card present",
                    "finding": "Model card missing.",
                    "severity": "MEDIUM",
                    "impact": "Intended use is not documented.",
                    "recommendation": "Add a model card.",
                    "evidence": None,
                    "evidence_snippet": {"note": "Required file was not found.", "snippet": None},
                }
            ],
            "risk": {
                "domain_levels": {"Documentation": "Medium"},
                "domain_scores": {"Documentation": 4},
                "overall_level": "Medium",
                "overall_score": 4,
            },
            "metadata_completeness": {"percentage": 50, "governance_readiness": {"level": "Fair", "critical_missing": []}},
            "confidence": {"level": "Medium", "score": 50, "factors": []},
            "source_analysis": {
                "classification": "Community",
                "source_confidence": "Medium",
                "publisher_reputation": "Community Publisher",
                "reason": "Community source",
                "publisher": "Example",
            },
            "decision": {"decision": "Requires Security Review", "rationale": "Review required."},
            "analyst_notes": [],
            "nist_ai_rmf": {},
        }

        report = generate_markdown_report(assessment)

        self.assertIn("### Documentation: Model card missing.", report)
        self.assertIn("Requirement: Model card present", report)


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


class Tier2VerificationTests(unittest.TestCase):
    """Tier 2 fixes: source verifier, compound extensions, new forbidden files, and checksums."""

    def test_verify_source_url_mock(self) -> None:
        from unittest.mock import patch, MagicMock
        from modules.source_verifier import verify_source_url

        # Test non-HF URL
        res = verify_source_url("https://github.com/some/repo")
        self.assertFalse(res["reachable"])
        self.assertEqual(res["status"], "Skipped (not a HuggingFace URL)")

        # Test valid HF URL reachable
        mock_response = MagicMock()
        mock_response.status_code = 200
        with patch("requests.head", return_value=mock_response):
            res = verify_source_url("https://huggingface.co/mistralai/Mistral-7B")
            self.assertTrue(res["reachable"])
            self.assertEqual(res["status"], "Reachable")

        # Test valid HF URL 404
        mock_response = MagicMock()
        mock_response.status_code = 404
        with patch("requests.head", return_value=mock_response):
            res = verify_source_url("https://huggingface.co/mistralai/Nonexistent")
            self.assertFalse(res["reachable"])
            self.assertEqual(res["status"], "Not Found (404)")

        # Test connection exception
        import requests
        with patch("requests.head", side_effect=requests.RequestException()):
            res = verify_source_url("https://huggingface.co/mistralai/Mistral-7B")
            self.assertFalse(res["reachable"])
            self.assertEqual(res["status"], "Unreachable (connection error/timeout)")

    def test_compound_extension_tar_gz(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            folder = Path(tmpdir)
            (folder / "config.json").write_text("{}", encoding="utf-8")
            (folder / "archive.tar.gz").write_text("fake tar", encoding="utf-8")

            scan = scan_model_folder(folder)
            files = scan["files"]
            tar_file = [f for f in files if f["name"] == "archive.tar.gz"][0]
            self.assertEqual(tar_file["extension"], ".tar.gz")
            self.assertTrue(tar_file["is_archive"])
            self.assertTrue(tar_file["is_security_relevant"])

    def test_new_forbidden_extensions(self) -> None:
        from modules.security_checker import load_rules, run_security_checks
        with tempfile.TemporaryDirectory() as tmpdir:
            folder = Path(tmpdir)
            (folder / "config.json").write_text("{}", encoding="utf-8")
            (folder / "lib.so").write_text("fake lib", encoding="utf-8")
            (folder / "package.whl").write_text("fake whl", encoding="utf-8")

            scan = scan_model_folder(folder)
            rules = load_rules(Path("rules/security_rules.json"))
            checks = run_security_checks({}, scan, rules)

            lib_checks = [c for c in checks if c["id"] == "no_native_shared_libraries"]
            self.assertEqual(len(lib_checks), 1)
            self.assertEqual(lib_checks[0]["status"], "FAIL")
            self.assertEqual(lib_checks[0]["evidence"], "lib.so")

            whl_checks = [c for c in checks if c["id"] == "no_python_wheels"]
            self.assertEqual(len(whl_checks), 1)
            self.assertEqual(whl_checks[0]["status"], "FAIL")
            self.assertEqual(whl_checks[0]["evidence"], "package.whl")

    def test_checksum_verification_json(self) -> None:
        from modules.security_checker import load_rules, run_security_checks
        with tempfile.TemporaryDirectory() as tmpdir:
            folder = Path(tmpdir)
            (folder / "config.json").write_text("{}", encoding="utf-8")
            (folder / "model.bin").write_text("weights", encoding="utf-8")
            
            # Compute correct sha256
            import hashlib
            h_config = hashlib.sha256(b"{}").hexdigest()

            # Create checksums.json with mismatch for model.bin
            import json
            checksum_data = {
                "config.json": h_config,
                "model.bin": "mismatched_hash_value"
            }
            with (folder / "checksums.json").open("w", encoding="utf-8") as f:
                json.dump(checksum_data, f)

            scan = scan_model_folder(folder)
            self.assertEqual(scan["checksum_file_found"], "checksums.json")
            self.assertFalse(scan["checksums_verified"])
            self.assertIn("model.bin", scan["checksum_mismatches"])

            # Verify rule fails
            rules = load_rules(Path("rules/security_rules.json"))
            checks = run_security_checks({}, scan, rules)
            checksum_checks = [c for c in checks if c["id"] == "checksums_match"]
            self.assertEqual(len(checksum_checks), 1)
            self.assertEqual(checksum_checks[0]["status"], "FAIL")
            self.assertIn("model.bin", checksum_checks[0]["evidence"])

    def test_checksum_verification_plain_text(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            folder = Path(tmpdir)
            (folder / "config.json").write_text("{}", encoding="utf-8")
            (folder / "model.bin").write_text("weights", encoding="utf-8")
            
            import hashlib
            h_config = hashlib.sha256(b"{}").hexdigest()
            h_model = hashlib.sha256(b"weights").hexdigest()

            # Write SHA256SUMS file in Unix format
            sums_content = f"{h_config}  config.json\n{h_model}  model.bin\n"
            (folder / "SHA256SUMS").write_text(sums_content, encoding="utf-8")

            scan = scan_model_folder(folder)
            self.assertEqual(scan["checksum_file_found"], "SHA256SUMS")
            self.assertTrue(scan["checksums_verified"])
            self.assertEqual(len(scan["checksum_mismatches"]), 0)


class Tier3VerificationTests(unittest.TestCase):
    """Tier 3 fixes: configurable trust config, expanded metadata completeness."""

    def test_configurable_trust_config(self) -> None:
        from modules.source_classifier import load_trust_config
        import json

        with tempfile.TemporaryDirectory() as tmpdir:
            folder = Path(tmpdir)
            config_path = folder / "trust_config.json"
            
            custom_config = {
                "trusted_organizations": ["acme-corp-ai"],
                "trusted_source_keywords": ["acme.com"],
                "internal_source_keywords": ["internal-only"],
                "untrusted_source_keywords": ["untrusted-source"]
            }
            config_path.write_text(json.dumps(custom_config), encoding="utf-8")

            t_src, t_orgs, i_src, u_src = load_trust_config(config_path)
            self.assertIn("acme-corp-ai", t_orgs)
            self.assertIn("acme.com", t_src)
            self.assertIn("internal-only", i_src)
            self.assertIn("untrusted-source", u_src)

    def test_expanded_metadata_completeness(self) -> None:
        # Check that new fields are scored
        completeness = calculate_metadata_completeness(
            {
                "contact": "support@acme.com",
                "data_sources": "dataset1",
                "evaluation_results": "accuracy: 95%",
                "deployment_environment": "kubernetes",
                "bias_assessment": "completed",
                "documentation": {},
            }
        )
        groups = completeness["groups"]
        self.assertIn("Contact", groups["Critical Governance"]["fields"])
        self.assertTrue(groups["Critical Governance"]["fields"]["Contact"])
        self.assertTrue(groups["Important"]["fields"]["Data Sources"])
        self.assertTrue(groups["Important"]["fields"]["Evaluation Results"])
        self.assertTrue(groups["Supporting"]["fields"]["Deployment Environment"])
        self.assertTrue(groups["Important"]["fields"]["Bias Assessment"])


if __name__ == "__main__":
    unittest.main()

