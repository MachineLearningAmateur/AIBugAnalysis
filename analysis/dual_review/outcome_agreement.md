# Top-level outcome agreement

Source: `scripts/analyze_dual_reviews.py` joining the two sealed reviews
(`reviews/codex/review_results.jsonl`, `reviews/claude/review_results.jsonl`)
by `case_id`. Machine-readable values: `agreement_metrics.json`.

## Exact outcome agreement

- 81 / 100 cases (81.0%), Cohen's κ = 0.7141.
- Confusion matrix: `outcome_confusion.csv`. Full disagreement listing with
  both reviewers' reasoning: `outcome_disagreements.csv`.

Both reviewers agree perfectly on all 20 merged PRs (6
MERGED_AFTER_HUMAN_CORRECTION + 14 MERGED_NO_OBSERVED_CORRECTION). All 19
disagreements lie inside the unmerged/uncertain triangle
{TECHNICAL_FAILURE_EVIDENCE, NONTECHNICAL_REJECTION, UNCLEAR}.

## Binary technical-defect judgment

`technical_defect_evidence` = outcome ∈ {TECHNICAL_FAILURE_EVIDENCE,
MERGED_AFTER_HUMAN_CORRECTION}.

- Exact agreement: 85 / 100 (85.0%), Cohen's κ = 0.6914.
- Consensus: **BOTH_YES = 51**, BOTH_NO = 34, DISPUTED = 15.
- Both reviewers identified the same 45 TECHNICAL_FAILURE_EVIDENCE cases and
  the same 6 MERGED_AFTER_HUMAN_CORRECTION cases.
- In the 15 disputed cases, Codex says defect-yes in 6 and Claude says
  defect-yes in 9 — no strong one-sided severity bias.

## Derived datasets

- `data/derived/aidev_consensus_technical_cases.parquet` — 51 BOTH_YES cases.
- `data/derived/aidev_disputed_technical_cases.parquet` — 15 disputed cases,
  both reviewers' original labels and reasoning preserved. These do not enter
  the primary AIDev-vs-SSR analysis unless explicitly used in a sensitivity
  analysis.
- `data/derived/aidev_consensus_code_state_cases.parquet` — 48 cases that are
  BOTH_YES **and** where both reviewers place `failure_scope` in
  {CODE_STATE, BOTH} (CODE_STATE vs BOTH counts as compatible). The 3
  BOTH_YES cases excluded by this rule are 018, 019, 092 (a REPAIR_PROCESS
  or UNKNOWN scope on at least one side).
