# Methodology notes

## Separation of stages

1. Freeze the selected AIDev manifest and evidence packets.
2. Freeze the review rubric.
3. Run two independent blind reviews with incremental persistence.
4. Compare without overwriting either original review.
5. Adjudicate, if needed, into a new artifact.
6. Freeze final AIDev classifications in a new derived artifact while preserving both original reviews.

This ordering prevents one reviewer's judgments from anchoring the other and preserves the independence of the empirical classifications.

## Claims

`MERGED_NO_OBSERVED_CORRECTION` means only that no substantive correction appears in the frozen evidence. It is not “success” or proof of correctness. Likewise, rejection does not establish technical failure.

The 100 PRs are a fixed, immutable review set, not necessarily a representative population. Reviewer summaries must not report their proportions as population rates. This repository must not add, remove, or replace sample cases.

## Immutability

Packet SHA-256 hashes identify the evidence snapshot. Per-case reviewer JSON files are canonical incremental research artifacts. Combined JSONL files are reproducible projections, and later comparison/adjudication outputs are separate derived artifacts.

## Known evidence limits

Cached GitHub records may be incomplete, raw commit tables do not always contain event timestamps, and not every case has a defensible later state or runnable execution artifact. Unavailable evidence is explicit and should yield `UNCLEAR` when it prevents a defensible judgment.

## Scope boundary

This repository supports only the fixed 100-PR evidence freeze, independent Codex and Claude reviews, post-completion agreement analysis, and final AIDev classification freeze. SWE-smith, SSR, synthetic bug generation, model training, cross-dataset comparisons, and all other experiments belong in separate repositories.
