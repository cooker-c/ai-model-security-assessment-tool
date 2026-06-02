# AI MODEL SECURITY ONBOARDING ASSESSMENT

## Executive Summary
Model: Uploaded  model
Model Type: Large Language Model (LLM)
Model Type Confidence: High
Version: Unknown
Publisher Reputation: Community Publisher
Metadata Completeness Overall: 78%
Assessment Confidence: High Confidence (80%)
Overall Onboarding Risk: Low (6)
Final Onboarding Decision: Approved With Conditions

The model can proceed if the documented gaps are remediated before production use.

## Assessment Scope
Evaluated:
✓ Governance
✓ Documentation
✓ Supply Chain
✓ Security Artifacts

Not Evaluated:
✗ Model Safety
✗ Hallucination Risk
✗ Prompt Injection Resistance
✗ Bias
✗ Jailbreak Resistance
✗ Data Leakage Risk

## Onboarding Risk Explanation
- Governance: Medium (3)
- Documentation: Medium (3)
- Supply Chain: Low (0)
- Security: Low (0)

Publisher: unsloth
Publisher reputation: Community Publisher
Source rationale: A model registry-style source model was documented, but the publisher is not in the local trusted organization list.

## Model Type Detection
Detected Type: Large Language Model (LLM)
Confidence: High
Evidence:
- model_type=causal_lm
- architecture=Qwen2ForCausalLM

## Metadata Completeness
Required: 100% (4/4)
Optional: 50% (2/4)
Advanced: 67% (2/3)
Overall: 78%

## Assessment Confidence
- Metadata is partially complete.
- README and model card evidence are available.
- Source publisher reputation is Community Publisher.

## Metadata Discovery
Sources inspected: README.md, README.md YAML front matter, adapter_config.json
Normalized field evidence:
Architecture:
- Value: Qwen2ForCausalLM
- Confidence: High
- Source: adapter_config.json
- Evidence: adapter_config.json.auto_mapping.base_model_class
Description:
- Value: Uploaded  model
- Confidence: Medium
- Source: README.md
- Evidence: README heading or first line
License:
- Value: apache-2.0
- Confidence: High
- Source: README.md YAML front matter
- Evidence: README.md YAML front matter: license
Model Name:
- Value: Uploaded  model
- Confidence: Medium
- Source: README.md heading
- Evidence: First README heading
Model Type:
- Value: CAUSAL_LM
- Confidence: High
- Source: adapter_config.json
- Evidence: adapter_config.json.task_type
Owner:
- Value: mansonlee
- Confidence: Medium
- Source: README Pattern
- Evidence: README Pattern: developed by
Provenance:
- Value: unsloth/Qwen2.5-7B-Instruct-bnb-4bit
- Confidence: High
- Source: README.md YAML front matter
- Evidence: README.md YAML front matter: base_model
Repository:
- Value: unsloth/Qwen2.5-7B-Instruct-bnb-4bit
- Confidence: High
- Source: adapter_config.json
- Evidence: adapter_config.json.source_model
Source:
- Value: unsloth/Qwen2.5-7B-Instruct-bnb-4bit
- Confidence: High
- Source: adapter_config.json
- Evidence: adapter_config.json.source_model
Source Model:
- Value: unsloth/Qwen2.5-7B-Instruct-bnb-4bit
- Confidence: High
- Source: adapter_config.json
- Evidence: adapter_config.json.source_model

## Checklist
[PASS] Governance - Owner present
[FAIL] Governance - Version present
[PASS] Governance - License present
[PASS] Governance - Source documented
[PASS] Documentation - README present
[PASS] Documentation - Model card present
[PASS] Documentation - Description present
[FAIL] Documentation - Limitations documented
[PASS] Supply Chain - Trusted source
[PASS] Supply Chain - Repository documented
[PASS] Supply Chain - Provenance available
[PASS] Security - Model artifact available
[PASS] Security - No pickle files
[PASS] Security - No executable files
[PASS] Security - No suspicious scripts

## Findings Analysis
### Governance: Version present
Finding: Model version information missing.
Impact: The organization cannot reliably track approved releases or rollback targets.
Evidence: metadata.version
Evidence Note: Field 'version' was not found in inspected metadata or model card sources.
Evidence Snippet:
```text
# README.md
1: ---
2: base_model: unsloth/Qwen2.5-7B-Instruct-bnb-4bit
3: tags:
4: - text-generation-inference
5: - transformers
6: - unsloth
7: - qwen2
8: - trl
9: license: apache-2.0
10: language:
11: - en
12: ---
13: 
14: # Uploaded  model
15: 
16: - **Developed by:** mansonlee
17: - **License:** apache-2.0
18: - **Finetuned from model :** unsloth/Qwen2.5-7B-Instruct-bnb-4bit
19: 
20: This qwen2 model was trained 2x faster with [Unsloth](https://github.com/unslothai/unsloth)
21: 
22: [<img src="https://raw.githubusercontent.com/unslothai/unsloth/main/images/unsloth%20made%20with%20love.png" width="200"/>](https://github.com/unslothai/unsloth)
```

### Documentation: Limitations documented
Finding: Model limitations are not documented.
Impact: Users may apply the model outside safe or validated operating boundaries.
Evidence: README.md/model_card.md
Evidence Note: Expected evidence was not found for: limitation, limitations, known issues, out of scope, not intended, supports only, does not, requirements.
Evidence Snippet:
```text
# README.md
1: ---
2: base_model: unsloth/Qwen2.5-7B-Instruct-bnb-4bit
3: tags:
4: - text-generation-inference
5: - transformers
6: - unsloth
7: - qwen2
8: - trl
9: license: apache-2.0
10: language:
11: - en
12: ---
13: 
14: # Uploaded  model
15: 
16: - **Developed by:** mansonlee
17: - **License:** apache-2.0
18: - **Finetuned from model :** unsloth/Qwen2.5-7B-Instruct-bnb-4bit
19: 
20: This qwen2 model was trained 2x faster with [Unsloth](https://github.com/unslothai/unsloth)
21: 
22: [<img src="https://raw.githubusercontent.com/unslothai/unsloth/main/images/unsloth%20made%20with%20love.png" width="200"/>](https://github.com/unslothai/unsloth)
```


## Recommendations
- [Governance] Provide a stable model version or release identifier.
- [Documentation] Document model limitations, out-of-scope uses, and known failure modes.

## Final Decision
Approved With Conditions
