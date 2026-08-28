# Cross-model agreement

This analysis compares the two sealed independent reviews without resolving or overwriting disagreements.

## Agreement metrics

| Field | Exact agreement | Rate | Cohen's κ |
|---|---:|---:|---:|
| outcome_classification | 81/100 | 81.0% | 0.7141 |
| failure_pattern | 65/100 | 65.0% | 0.5531 |
| failure_scope | 66/100 | 66.0% | 0.4897 |
| verification_level | 59/100 | 59.0% | 0.4533 |

Cases with at least one disagreement: **71**.

## outcome_classification confusion

| Codex \ Claude | MERGED_AFTER_HUMAN_CORRECTION | MERGED_NO_OBSERVED_CORRECTION | NONTECHNICAL_REJECTION | TECHNICAL_FAILURE_EVIDENCE | UNCLEAR |
|---|---:|---:|---:|---:|---:|
| MERGED_AFTER_HUMAN_CORRECTION | 6 | 0 | 0 | 0 | 0 |
| MERGED_NO_OBSERVED_CORRECTION | 0 | 14 | 0 | 0 | 0 |
| NONTECHNICAL_REJECTION | 0 | 0 | 9 | 4 | 0 |
| TECHNICAL_FAILURE_EVIDENCE | 0 | 0 | 3 | 45 | 3 |
| UNCLEAR | 0 | 0 | 4 | 5 | 7 |

## failure_pattern confusion

| Codex \ Claude | OTHER_TECHNICAL_PATTERN | UNASSIGNED | broke_existing_contract_or_behavior | disproportionate_or_duplicative_solution | false_premise_about_existing_code | incomplete_change_propagation | masked_symptom_instead_of_fixing | misdiagnosed_root_cause | unverified_trial_and_error | vacuous_verification | violated_project_constraint_or_convention | wrong_baseline_or_branch |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| OTHER_TECHNICAL_PATTERN | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| UNASSIGNED | 1 | 34 | 0 | 3 | 0 | 1 | 0 | 1 | 1 | 2 | 0 | 0 |
| broke_existing_contract_or_behavior | 0 | 1 | 2 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 1 | 0 |
| disproportionate_or_duplicative_solution | 0 | 0 | 0 | 2 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| false_premise_about_existing_code | 0 | 0 | 0 | 0 | 5 | 1 | 2 | 0 | 1 | 1 | 0 | 0 |
| incomplete_change_propagation | 0 | 1 | 0 | 0 | 0 | 5 | 0 | 0 | 0 | 1 | 0 | 0 |
| masked_symptom_instead_of_fixing | 0 | 2 | 0 | 0 | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 0 |
| misdiagnosed_root_cause | 0 | 2 | 1 | 0 | 1 | 0 | 2 | 5 | 0 | 1 | 0 | 0 |
| unverified_trial_and_error | 0 | 1 | 0 | 0 | 0 | 0 | 0 | 1 | 3 | 0 | 1 | 0 |
| vacuous_verification | 0 | 0 | 0 | 0 | 1 | 1 | 0 | 0 | 0 | 1 | 0 | 0 |
| violated_project_constraint_or_convention | 0 | 0 | 0 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 5 | 0 |
| wrong_baseline_or_branch | 0 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 2 |

## failure_scope confusion

| Codex \ Claude | BOTH | CODE_STATE | REPAIR_PROCESS | UNKNOWN |
|---|---:|---:|---:|---:|
| BOTH | 12 | 7 | 0 | 2 |
| CODE_STATE | 9 | 20 | 0 | 3 |
| REPAIR_PROCESS | 1 | 1 | 0 | 2 |
| UNKNOWN | 4 | 4 | 1 | 34 |

## verification_level confusion

| Codex \ Claude | CI_VERIFIED | EXECUTION_VERIFIED | HUMAN_CORRECTION_VERIFIED | LLM_INFERRED | REVIEW_EVIDENCE | UNCLEAR_VERIFICATION |
|---|---:|---:|---:|---:|---:|---:|
| CI_VERIFIED | 6 | 0 | 0 | 2 | 0 | 5 |
| EXECUTION_VERIFIED | 0 | 3 | 0 | 0 | 0 | 0 |
| HUMAN_CORRECTION_VERIFIED | 0 | 1 | 6 | 0 | 0 | 0 |
| LLM_INFERRED | 0 | 0 | 0 | 3 | 1 | 2 |
| REVIEW_EVIDENCE | 0 | 0 | 0 | 3 | 28 | 20 |
| UNCLEAR_VERIFICATION | 0 | 0 | 0 | 7 | 0 | 13 |
