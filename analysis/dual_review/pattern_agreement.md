# Fine-grained pattern agreement

Source: `scripts/analyze_dual_reviews.py` and
`scripts/apply_pattern_families.py`. Machine-readable values:
`agreement_metrics.json`.

## Fine-grained labels

Among the 49 cases where **both** reviewers assigned an actual technical
pattern (neither side `UNASSIGNED`):

- Exact agreement: 31 / 49 (63.3%), Cohen's κ = 0.5828.
- Confusion matrix: `pattern_confusion.csv`.
- Ranked disagreement pairs: `pattern_disagreement_pairs.csv`.
- Full disagreement listing with reasoning: `pattern_disagreements.csv`.

Two of the 51 consensus technical-defect cases (035, 092) have a pattern
from Codex only (Claude left `UNASSIGNED`); they are outside the 49-case
pattern comparison.

Disagreements are **not** uniformly diffuse. Five of the 18 concentrate in
the triangle {false_premise_about_existing_code, misdiagnosed_root_cause,
masked_symptom_instead_of_fixing}; eight more pair a verification-process
label (vacuous_verification, unverified_trial_and_error) against a
code-state label — a facet-priority conflict rather than label adjacency.
See `analysis/taxonomy/family_mapping_analysis.md` for the full structure.

## Broad pattern families (frozen taxonomy v1, 2026-08-29)

Applying `analysis/taxonomy/proposed_pattern_families.yaml` (frozen as
taxonomy v1; see `analysis/taxonomy/frozen_failure_taxonomy_v1.md`)
deterministically to both reviewers' original labels:

- Exact agreement: 36 / 49 (73.5%), Cohen's κ = 0.6575.
- Resolves 5 of the 18 fine-grained disagreements (the proposed
  CONTRACT_VIOLATION merge was dropped at review).
- Confusion matrix: `pattern_family_confusion.csv`.
- Remaining 13 disagreements: `pattern_family_disagreements.csv`
  (cases 001, 004, 016, 017, 018, 022, 023, 027, 028, 048, 049, 050, 067).

Fine-grained labels are preserved in every derived dataset alongside the
family columns (`codex_pattern` / `claude_pattern` next to
`codex_pattern_family` / `claude_pattern_family`).
