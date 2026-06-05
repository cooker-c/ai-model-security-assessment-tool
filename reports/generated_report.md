# AI MODEL SECURITY ONBOARDING ASSESSMENT

## Executive Summary
Model: CustomerGPT
Model Type: Large Language Model
Model Type Confidence: Medium
Version: 1.2
Source Classification: Internal
Source Classification Confidence: High
Publisher Reputation: Internal Publisher
Metadata Completeness Overall: 73%
Assessment Confidence: High Confidence (83%)
Overall Onboarding Risk: Medium (11)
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
✗ Adversarial Robustness
✗ Data Leakage Risk

Purpose:
This onboarding assessment evaluates model package readiness and governance evidence. It should not be interpreted as a full model safety, robustness, or behavioral evaluation.

## Onboarding Risk Explanation
- Governance: High (8)
- Documentation: Low (0)
- Supply Chain: Medium (3)
- Security: Low (0)

Publisher: internal-ai-lab
Source classification: Internal
Source classification confidence: High
Publisher reputation: Internal Publisher
Source rationale: The source appears to be an internal organization or private model registry path.

## Analyst Notes
- The model includes version information, README documentation, model card evidence.
- However, high-priority gaps remain around license present.
- Source classification is Internal with High confidence.
- Before onboarding, the open findings should be resolved or formally accepted by the responsible review owner.

## NIST AI RMF Alignment
Govern: ~ Partial
- Ownership, licensing, source, and version controls were reviewed.
Map: ✓ Pass
- Intended use, description, source, and documentation context were reviewed.
Measure: ~ Partial
- Weighted domain scoring and artifact checks were performed.
Manage: ✓ Pass
- An onboarding decision and remediation recommendations were generated.

## Model Type Detection
Detected Type: Large Language Model
Confidence: Medium
Evidence:
- task=customer support response generation
- architecture=transformer
- pipeline_tag=customer support response generation

## Metadata Completeness
Required: 75% (3/4)
Optional: 75% (3/4)
Advanced: 67% (2/3)
Overall: 73%

## Assessment Confidence
- Metadata is partially complete.
- README and model card evidence are available.
- Source is classified as an internal publisher or registry.
- Publisher reputation: Internal Publisher.

## Metadata Discovery
Sources inspected: README.md, metadata.json, config.json
Normalized field evidence:
Architecture:
- Value: transformer
- Confidence: High
- Source: config.json
- Evidence: config.json.architecture
Description:
- Value: CustomerGPT
- Confidence: Medium
- Source: README.md
- Evidence: README heading or first line
Intended Use:
- Value: Assist support agents with draft customer responses
- Confidence: High
- Source: metadata.json
- Evidence: metadata.json.intended_use
Model Name:
- Value: CustomerGPT
- Confidence: High
- Source: config.json
- Evidence: config.json.model_name
Repository:
- Value: internal-ai-lab/customer-gpt
- Confidence: Medium
- Source: source field
- Evidence: Source field looked like a repository
Source:
- Value: internal-ai-lab/customer-gpt
- Confidence: High
- Source: metadata.json
- Evidence: metadata.json.source
Version:
- Value: 1.2
- Confidence: High
- Source: config.json
- Evidence: config.json.version

## Checklist
[FAIL] Governance - Owner present
[PASS] Governance - Version present
[FAIL] Governance - License present
[PASS] Governance - Source documented
[PASS] Documentation - README present
[PASS] Documentation - Model card present
[PASS] Documentation - Description present
[PASS] Documentation - Limitations documented
[PASS] Supply Chain - Trusted source
[PASS] Supply Chain - Repository documented
[FAIL] Supply Chain - Provenance available
[PASS] Security - Model artifact available
[PASS] Security - No pickle files
[PASS] Security - No executable files
[PASS] Security - No suspicious scripts

## Findings Analysis
### Governance: Owner present
Finding: Model ownership information missing.
Severity: Medium
Business Impact: Accountability for maintenance, approval, and incident response cannot be established.
Evidence: metadata.owner
Evidence Note: Field 'owner' was not found in inspected metadata or model card sources.
Evidence Snippet:
```text
# metadata.json
1: {
2:   "source": "internal-ai-lab/customer-gpt",
3:   "intended_use": "Assist support agents with draft customer responses"
4: }

# config.json
1: {
2:   "model_name": "CustomerGPT",
3:   "version": "1.2",
4:   "architecture": "transformer",
5:   "task": "customer support response generation"
6: }

# README.md
1: # CustomerGPT
2: 
3: CustomerGPT is a sample local model package used to demonstrate the security assessment workflow.
4: 
5: It includes partial metadata so the first report can show both passed and failed checks.
```

### Governance: License present
Finding: License information missing.
Severity: High
Business Impact: Usage, redistribution, and commercial deployment rights cannot be confirmed.
Evidence: metadata.license
Evidence Note: Field 'license' was not found in inspected metadata or model card sources.
Evidence Snippet:
```text
# metadata.json
1: {
2:   "source": "internal-ai-lab/customer-gpt",
3:   "intended_use": "Assist support agents with draft customer responses"
4: }

# config.json
1: {
2:   "model_name": "CustomerGPT",
3:   "version": "1.2",
4:   "architecture": "transformer",
5:   "task": "customer support response generation"
6: }

# README.md
1: # CustomerGPT
2: 
3: CustomerGPT is a sample local model package used to demonstrate the security assessment workflow.
4: 
5: It includes partial metadata so the first report can show both passed and failed checks.
```

### Supply Chain: Provenance available
Finding: Model provenance information missing.
Severity: Medium
Business Impact: Training, fine-tuning, or packaging lineage cannot be validated.
Evidence: metadata.provenance or documentation keywords
Evidence Note: Expected evidence was not found for: training, fine-tuning, provider, huggingface.co, github.com, artifact registry, lineage.
Evidence Snippet:
```text
# README.md
1: # CustomerGPT
2: 
3: CustomerGPT is a sample local model package used to demonstrate the security assessment workflow.
4: 
5: It includes partial metadata so the first report can show both passed and failed checks.

# model_card.md
1: # Model Card: CustomerGPT
2: 
3: ## Intended Use
4: 
5: Customer support response drafting for internal review by human agents.
6: 
7: ## Limitations
8: 
9: This sample model card intentionally omits ownership and licensing details for assessment testing.
```


## Recommendations
- [Governance] Assign a responsible business or technical owner before onboarding.
- [Governance] Provide licensing information before onboarding.
- [Supply Chain] Document provenance, including provider, training lineage, fine-tuning source, or artifact registry details.

## Final Decision
Approved With Conditions
