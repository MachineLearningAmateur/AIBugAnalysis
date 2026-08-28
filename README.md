# AIDev 100-PR Blind Review

This repository is strictly for the independent classification of a fixed set of 100 AIDev pull requests.

Its only purpose is to freeze common evidence, obtain independent Codex and Claude classifications under one rubric, measure agreement and disagreements after both reviews finish, and preserve the final AIDev classifications.

## Workflow

```text
100 fixed AIDev PRs
→ frozen evidence packets
→ independent Codex review
→ independent Claude review
→ agreement analysis
→ freeze final AIDev classifications
```

Reviewers see the same immutable packet hashes, save every case immediately, and cannot compare results until both reviews are complete.

## Current scope

This setup provides:

- the exact 100-PR manifest;
- a canonical blind-review protocol and rubric;
- strict evidence-packet and review-result schemas;
- a read-only evidence builder for the existing AIDev project;
- incremental, resumable per-case review tooling;
- validation and completion-marker safeguards;
- post-completion agreement and disagreement analysis; and
- preservation of original and final AIDev classification artifacts.

It must never be used to run SWE-smith, generate synthetic bugs, train models, compare AIDev against SSR, modify the 100-PR sample, change the rubric based on another experiment, or perform unrelated research.

## Quick start

Create an environment and install the project:

```bash
python -m venv .venv
# PowerShell: .venv\Scripts\Activate.ps1
# Linux/WSL2: source .venv/bin/activate
python -m pip install -e .
```

Check that the canonical AIDev inputs are readable without writing packets:

```bash
python scripts/build_evidence_packets.py --check
```

Build and freeze packets only when the evidence snapshot is ready:

```bash
python scripts/build_evidence_packets.py
python scripts/validate_evidence_packets.py
```

Review workflow commands are documented in [docs/aidev_blind_review_protocol.md](docs/aidev_blind_review_protocol.md). Do not create a `COMPLETE` marker manually.

## Copy/paste agent prompts

Use the coordinator prompt once to prepare the shared evidence. After the evidence snapshot validates, launch Codex and Claude separately with the reviewer prompt, replacing the bracketed values. Do not run both reviewers in the same agent session.

### Evidence-freeze coordinator

```text
Work in D:\Code Projects\algoverse\SSR_AIDev_Coverage.

Act only as the evidence-freeze coordinator for the fixed 100-PR AIDev sample. Read README.md, docs/evidence_packet_spec.md, and docs/aidev_blind_review_protocol.md before acting.

Your task is to:
1. Confirm data/pr_manifest.csv still contains exactly the fixed 100 unique PRs.
2. Run: python -B scripts/build_evidence_packets.py --check
3. If that passes, run: python -B scripts/build_evidence_packets.py
4. Run: python -B scripts/validate_evidence_packets.py
5. Report the packet count, snapshot-manifest hash, packet-validation result, source availability, and any limitations.

Do not classify any PR. Do not write into reviews/codex/** or reviews/claude/**. Do not inspect or copy old AIDev classifications, prior consensus labels, or outcome-signaling analysis. Do not browse GitHub or fetch mutable evidence. Do not alter the 100-PR manifest or canonical rubric. Do not run SWE-smith, SSR, synthetic-bug generation, training, or unrelated experiments. Stop if validation fails rather than starting a review.
```

### Independent reviewer

Run this once with `REVIEWER=codex` and again in a completely separate session with `REVIEWER=claude`:

```text
Work in D:\Code Projects\algoverse\SSR_AIDev_Coverage.

You are beginning the independent blind AIDev review as REVIEWER=[codex|claude]. Your exact model is MODEL=[exact model name or UNKNOWN] and provider is PROVIDER=[provider name or UNKNOWN].

First read README.md and your role-specific instruction file: AGENTS.md for Codex or CLAUDE.md for Claude. Then read docs/aidev_blind_review_protocol.md, docs/aidev_review_rubric.md, and docs/evidence_packet_spec.md in full.

This is an independent blind review. Do not inspect prior AI labels, prior consensus results, old AIDev classifier output, mutable web evidence, or the other reviewer's directory or outputs. Once review starts, every shared repository file is read-only. Codex may modify only reviews/codex/**; Claude may modify only reviews/claude/**. Do not modify README.md, docs/**, data/**, schemas/**, scripts/**, analysis/**, the manifest, or the rubric.

Before reviewing, confirm data/evidence_snapshot_manifest.json exists and run:
python -B scripts/validate_evidence_packets.py

If the snapshot is missing or validation fails, stop and report the blocker without changing shared files.

Initialize only if review_metadata.json does not already exist:
python -B scripts/review_workflow.py init --reviewer [codex|claude] --model "[exact model name or UNKNOWN]" --provider "[provider or UNKNOWN]"

Then run:
python -B scripts/review_workflow.py status --reviewer [codex|claude]

Resume from progress.json. Review remaining packets in case-ID order. Immediately after each case:
1. Write reviews/[codex|claude]/cases/<case_id>.json using schemas/review_result.schema.json.
2. Save only the structured judgment, exact packet evidence IDs, and a short evidence-based justification—never private chain-of-thought.
3. Run: python -B scripts/review_workflow.py save --reviewer [codex|claude] --case-id <case_id>
4. Continue only when validation passes.

Do not re-review valid completed cases unless explicitly instructed. Do not compare, adjudicate, or speculate about the other reviewer. After all 100 cases are saved, run:
python -B scripts/review_workflow.py finalize --reviewer [codex|claude]

Never create COMPLETE manually or early. Report completion only after finalization passes.
```

## Canonical sources

- Review protocol: `docs/aidev_blind_review_protocol.md`
- Review rubric: `docs/aidev_review_rubric.md`
- Evidence specification: `docs/evidence_packet_spec.md`
