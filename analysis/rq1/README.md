# RQ1 derived datasets — status

RQ1 asks how failure patterns in real AI-agent PRs (AIDev) compare with a
synthetic-bug corpus. **The AIDev side is now frozen. No SSR data was
examined during the calibration or the freeze, and the taxonomy must not be
changed based on SSR bugs — any change requires a new version.**

## Status

- Dual-review calibration: **complete** —
  `analysis/dual_review/calibration_report.md`.
- Taxonomy: **FROZEN as v1 (2026-08-29)** —
  `analysis/taxonomy/frozen_failure_taxonomy_v1.md` (decisions: the
  CONTRACT_VIOLATION merge dropped, masked_symptom accepted into
  REPOSITORY_UNDERSTANDING, code-state precedence rule adopted for future
  reviews).
- `data/derived/aidev_rq1_primary_cases.parquet`: **generated — 35 cases.**
  Provenance in `data/derived/DERIVATION_METADATA.json`.

## Primary inclusion criteria (frozen)

1. `technical_defect_consensus == BOTH_YES` (both reviewers found
   technical-defect evidence) — 51 cases.
2. Code-state eligible: both `failure_scope` values in {CODE_STATE, BOTH}
   — 48 cases (excluded: 018, 019, 092).
3. Both reviewers assigned a technical pattern and their broad pattern
   families agree under frozen v1 — **35 cases**. Excluded from the 48: 12
   family-disagreement cases (001, 004, 016, 017, 022, 023, 027, 028, 048,
   049, 050, 067; case 018 was already excluded by the scope rule) plus case
   035, where one reviewer assigned no pattern.

Strict-corpus family distribution: REPOSITORY_UNDERSTANDING 16,
INCOMPLETE_PROPAGATION 5, CONSTRAINT_VIOLATION 5, UNVERIFIED_TRIAL_AND_ERROR
3, BASELINE_STATE 2, BROKEN_CONTRACT 2, SOLUTION_SHAPE 2.

Pattern-family disagreements were never forced into consensus; cases failing
criterion 3 stay in `data/derived/aidev_consensus_code_state_cases.parquet`
(48 cases) for objective patch-property and sensitivity analyses. Disputed
technical cases (15) remain in `aidev_disputed_technical_cases.parquet` for
sensitivity analysis only.

## Reproduction

```
python scripts/analyze_dual_reviews.py
python scripts/apply_pattern_families.py
python scripts/build_rq1_aidev_dataset.py
```
