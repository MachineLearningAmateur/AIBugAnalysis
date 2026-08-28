# AIDev independent blind-review protocol

Version: 1.0

## Purpose

Codex and Claude independently classify the exact same 100 frozen evidence packets under `docs/aidev_review_rubric.md`. Packets, rubric, manifest, and snapshot hashes must be identical across reviews. The independent pass is complete before any cross-model comparison begins.

> This is an independent blind review. Do not inspect prior AI labels, prior consensus results, or the other reviewer's outputs before submitting your own classifications.

## Preconditions

1. `data/pr_manifest.csv` contains 100 unique case IDs and PRs.
2. `data/evidence_snapshot_manifest.json` exists and `scripts/validate_evidence_packets.py` passes.
3. The reviewer has read the canonical rubric and evidence specification.
4. No review artifact has been read from the other reviewer's directory.
5. No old classifier, pilot label, consensus result, or live GitHub evidence has been inspected.

The frozen packets are distributed with this repository. Reviewers do not need the original AIDev project and must not rebuild or refresh evidence independently.

## Directory ownership

Codex writes only under `reviews/codex/`; Claude writes only under `reviews/claude/`. Once blind review begins, neither reviewer may modify any shared repository file. `README.md`, the rubric and other documentation, manifests, evidence packets, schemas, scripts, and analysis paths are read-only throughout each independent pass. Each reviewer owns only:

```text
cases/<case_id>.json
review_metadata.json
progress.json
review_results.jsonl
COMPLETE
```

Per-case files are the canonical records. The JSONL file is a deterministic convenience artifact.

## Initialize

The reviewer initializes metadata before reading cases. Supply exact model/provider names when known and `UNKNOWN` otherwise:

```bash
python scripts/review_workflow.py init --reviewer codex --model "<model-or-UNKNOWN>" --provider "<provider-or-UNKNOWN>"
```

Use `--reviewer claude` for Claude. Initialization records SHA-256 hashes of the rubric, PR manifest, and evidence snapshot manifest. It refuses to initialize against a missing snapshot.

## Review and save one case at a time

Process cases in manifest order unless resuming. After completing a case:

1. Write `reviews/<reviewer>/cases/<case_id>.json` using `schemas/review_result.schema.json`.
2. Cite evidence IDs from that case's frozen packet.
3. Run the save command, which validates the case and updates progress:

```bash
python scripts/review_workflow.py save --reviewer codex --case-id 001
```

4. Continue only after validation succeeds.

Do not keep completed decisions only in chat memory. Do not re-review a completed, valid case unless the user explicitly requests a rerun. A saved file may be replaced only when its current form fails validation or a rerun is authorized.

Check resumable state at any time:

```bash
python scripts/review_workflow.py status --reviewer codex
```

The command reconstructs progress from valid per-case files, so an interrupted session resumes without depending on conversational memory.

## Result content

Save only the structured decision, exact evidence IDs, and a short evidence-based justification. Do not save private chain-of-thought, speculation about the other reviewer, consensus labels, or comparison/adjudication information.

## Finalize

After all 100 per-case files exist:

```bash
python scripts/review_workflow.py finalize --reviewer codex
```

Finalization:

- validates 100 unique manifest-matching case files;
- verifies each citation against the corresponding packet;
- verifies rubric, manifest, and evidence-snapshot hashes against metadata;
- deterministically rebuilds `review_results.jsonl` in case-ID order;
- updates completion metadata and progress; and
- creates `COMPLETE` only after final validation passes.

Never create `COMPLETE` manually or early. The optional reviewer summary may be generated only from that reviewer's own completed results and must not claim population rates.

## Comparison and preservation

Only after both completion markers exist may this run:

```bash
python scripts/compare_reviews.py
```

Comparison writes only to `analysis/cross_model/`. It never modifies reviewer case files or JSONL outputs and never adjudicates automatically. Later adjudication must create a separate artifact such as `analysis/cross_model/adjudicated_results.jsonl` while preserving original judgments.
