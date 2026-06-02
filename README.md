# ai-model-security-assessment-tool

A local AI Model Security Assessment Tool that evaluates model metadata, documentation, ownership, licensing, and governance requirements to generate security review reports and onboarding recommendations.

## Architecture

```text
main.py
|
+-- File Scanner
+-- Metadata Parser
+-- Security Checker
+-- Risk Engine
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
|   +-- security_checker.py
|   +-- risk_engine.py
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

## Current Scope

- Scans local model folders.
- Parses JSON metadata and Markdown documentation.
- Evaluates governance checks from JSON rules.
- Calculates a risk level and final decision.
- Generates a Markdown security assessment report.
