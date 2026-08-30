# RQ1 derived datasets — status

RQ1 asks how failure patterns in real AI-agent PRs (AIDev) compare with a
synthetic-bug corpus. **This directory currently records status only; no SSR
data has been examined and none may be examined until the taxonomy is
frozen.**

## Status

- Dual-review calibration: **complete** — see
  `analysis/dual_review/calibration_report.md`.
- Pattern-family mapping: **proposed, awaiting review** —
  `analysis/taxonomy/proposed_pattern_families.yaml` and
  `family_mapping_analysis.md`.
- Frozen taxonomy (`analysis/taxonomy/frozen_failure_taxonomy_v1.md`):
  **not created yet** (blocked on review of the proposal).
- `data/derived/aidev_rq1_primary_cases.parquet`: **not generated yet**.
  `scripts/build_rq1_aidev_dataset.py` refuses to run until the frozen
  taxonomy file exists.

## Planned primary inclusion criteria (proposed)

1. `technical_defect_consensus == BOTH_YES` (both reviewers found
   technical-defect evidence) — 51 cases.
2. Code-state eligible: both `failure_scope` values in {CODE_STATE, BOTH}
   — 48 cases.
3. Both reviewers assigned a technical pattern and their **broad pattern
   families** agree under the frozen mapping — 36 cases under the current
   proposal.

Pattern-family disagreements are never forced into consensus; cases failing
criterion 3 stay in the broader
`data/derived/aidev_consensus_code_state_cases.parquet` (48 cases) for
objective patch-property and sensitivity analyses. Disputed technical cases
(15) remain in `aidev_disputed_technical_cases.parquet` for sensitivity
analysis only.
