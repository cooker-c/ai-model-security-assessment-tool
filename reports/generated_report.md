# AI MODEL SECURITY ONBOARDING ASSESSMENT

## Executive Summary
Model: CustomerGPT
Version: 1.2
Source Classification: Unknown
Metadata Completeness: 67%
Assessment Confidence: Medium Confidence (75%)
Overall Risk: Medium (18)
Final Onboarding Decision: Requires Security Review

The assessment identified high-impact findings that require analyst review before onboarding.

## Risk Explanation
- Governance: High (10)
- Documentation: Low (0)
- Supply Chain: High (8)
- Security: Low (0)

Source rationale: The source appears to be an internal or registry path that needs local validation.

## Assessment Confidence
- Metadata is partially complete.
- README and model card are available.
- Source is documented but not locally trusted.

## Checklist
[FAIL] Governance - Owner present
[PASS] Governance - Version present
[FAIL] Governance - License present
[PASS] Governance - Source documented
[PASS] Documentation - README present
[PASS] Documentation - Model card present
[PASS] Documentation - Description present
[PASS] Documentation - Limitations documented
[FAIL] Supply Chain - Trusted source
[PASS] Supply Chain - Repository documented
[FAIL] Supply Chain - Provenance available
[PASS] Security - Model artifact available
[PASS] Security - No pickle files
[PASS] Security - No executable files
[PASS] Security - No suspicious scripts

## Findings Analysis
### Governance: Owner present
Finding: Model ownership information missing.
Impact: Accountability for maintenance, approval, and incident response cannot be established.
Evidence: metadata.owner
Evidence Note: Field 'owner' was not found in inspected metadata files.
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
```

### Governance: License present
Finding: License information missing.
Impact: Usage, redistribution, and commercial deployment rights cannot be confirmed.
Evidence: metadata.license
Evidence Note: Field 'license' was not found in inspected metadata files.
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
```

### Supply Chain: Trusted source
Finding: Model source is not classified as trusted.
Impact: The model may require additional validation before enterprise onboarding.
Evidence: The source appears to be an internal or registry path that needs local validation.
Evidence Note: Source was documented but did not match a locally trusted source pattern.
Evidence Snippet:
```text
# metadata.json
2:   "source": "internal-ai-lab/customer-gpt",
```

### Supply Chain: Provenance available
Finding: Model provenance information missing.
Impact: Training, fine-tuning, or packaging lineage cannot be validated.
Evidence: metadata.provenance
Evidence Note: Field 'provenance' was not found in inspected metadata files.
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
```


## Recommendations
- [Governance] Assign a responsible business or technical owner before onboarding.
- [Governance] Provide licensing information before onboarding.
- [Supply Chain] Use a trusted provider, document internal provenance, or complete a manual supply chain review.
- [Supply Chain] Document provenance, including provider, training lineage, fine-tuning source, or artifact registry details.

## Final Decision
Requires Security Review
