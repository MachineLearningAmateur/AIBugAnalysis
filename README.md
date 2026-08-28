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
- a committed frozen evidence snapshot plus the maintainer-only builder that produced it;
- incremental, resumable per-case review tooling;
- validation and completion-marker safeguards;
- post-completion agreement and disagreement analysis; and
- preservation of original and final AIDev classification artifacts.

It must never be used to run SWE-smith, generate synthetic bugs, train models, compare AIDev against SSR, modify the 100-PR sample, change the rubric based on another experiment, or perform unrelated research.

## Frozen evidence included

This repository already contains the shared evidence needed by both reviewers:

- 100 packets in `data/evidence_packets/`;
- `data/evidence_snapshot_manifest.json` with every packet's SHA-256 hash; and
- neutral execution artifacts where available.

Reviewers do **not** need the original AIDev project, its local filesystem path, GitHub access, or the evidence builder. Do not regenerate packets independently for each reviewer. Both reviewers must start from the same commit and validate the included snapshot with:

```bash
python -B scripts/validate_evidence_packets.py
```

The validation command requires Python and `jsonschema`. If they are unavailable, set them up before beginning the blind review and keep the environment outside the cloned repository so shared files remain unchanged. An agent may handle this prerequisite setup.

Review workflow commands are documented in [docs/aidev_blind_review_protocol.md](docs/aidev_blind_review_protocol.md). Do not run `build_evidence_packets.py` during review and do not create a `COMPLETE` marker manually.

## Copy/paste agent prompts

The maintainer has already performed the one-time evidence freeze. Run this prompt once with `REVIEWER=codex` and again, by a different person in a completely separate clone/session, with `REVIEWER=claude`:

```text
Work from the root of your clone of the AIBugAnalysis repository.

You are beginning the independent blind AIDev review as REVIEWER=[codex|claude]. Your exact model is MODEL=[exact model name or UNKNOWN] and provider is PROVIDER=[provider name or UNKNOWN].

First read README.md and your role-specific instruction file: AGENTS.md for Codex or CLAUDE.md for Claude. Then read docs/aidev_blind_review_protocol.md, docs/aidev_review_rubric.md, and docs/evidence_packet_spec.md in full.

This is an independent blind review. Do not inspect prior AI labels, prior consensus results, old AIDev classifier output, mutable web evidence, or the other reviewer's directory or outputs. Once review starts, every shared repository file is read-only. Codex may modify only reviews/codex/**; Claude may modify only reviews/claude/**. Do not modify README.md, docs/**, data/**, schemas/**, scripts/**, analysis/**, the manifest, or the rubric.

The frozen evidence is already included in this repository. Do not look for, clone, or request a separate AIDev source repository. Do not run scripts/build_evidence_packets.py. If Python or jsonschema is unavailable, set up the required runtime outside this repository before initializing the review.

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
