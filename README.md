# ai-model-security-assessment-tool

A local AI Model Security Assessment Tool that evaluates model metadata, documentation, ownership, licensing, supply chain trust, and security artifacts to generate analyst-style onboarding recommendations.

## Architecture

```text
main.py
|
+-- File Scanner
+-- Metadata Parser
+-- Source Classifier
+-- Security Checker
+-- Metadata Completeness Engine
+-- Confidence Engine
+-- Weighted Onboarding Risk Engine
+-- Decision Engine
+-- Report Generator
```

## Project Structure

```text
ai-model-security-assessment-tool/
|
+-- app.py
+-- main.py
+-- requirements.txt
+-- modules/
|   +-- __init__.py
|   +-- file_scanner.py
|   +-- metadata_parser.py
|   +-- source_classifier.py
|   +-- security_checker.py
|   +-- completeness.py
|   +-- confidence_engine.py
|   +-- risk_engine.py
|   +-- decision_engine.py
|   +-- report_generator.py
+-- rules/
|   +-- security_rules.json
+-- reports/
|   +-- .gitkeep
+-- sample_models/
    +-- Sample1/
    |   +-- config.json
    |   +-- metadata.json
    |   +-- README.md
    |   +-- model_card.md
    |   +-- model.bin
    +-- Sample2/
```

## Run Locally

```bash
python main.py sample_models/Sample1
streamlit run app.py
```

Models should be stored as separate folders inside `sample_models/`. For example,
assess `sample_models/Sample1`, not the parent `sample_models/` folder.

The Streamlit app supports three model sources:

- Sample library folders from `sample_models/`
- Uploaded `.zip` model packages
- A local folder path

Uploaded packages are extracted into `.streamlit_uploads/`, which is ignored by Git.

## Current Scope

- Scans local model folders.
- Parses JSON metadata and Markdown documentation.
- Evaluates categorized rules across Governance, Documentation, Supply Chain, and Security.
- Calculates metadata completeness and assessment confidence.
- Classifies model source trust as Trusted, Unknown, or Untrusted.
- Detects risky security artifacts such as pickle, executable, and shell/script files.
- Calculates weighted domain risk and overall onboarding risk.
- Generates an AI security analyst onboarding assessment report.
- Does not evaluate behavioral model safety risks such as bias, hallucination, prompt injection, jailbreak resistance, or data leakage.
