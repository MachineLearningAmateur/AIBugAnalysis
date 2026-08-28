# Frozen evidence-packet specification

## Principle

Both reviewers receive the same immutable, local snapshot. They do not browse GitHub independently. Missing evidence is stated explicitly rather than refreshed from mutable sources.

Each packet is `data/evidence_packets/<case_id>.json`, validates against `schemas/evidence_packet.schema.json`, and contains neutral evidence IDs that reviewers cite exactly.

## Included evidence

Where cached data exists, a packet contains:

- case ID, repository, PR number, and URL;
- PR title, body, lifecycle facts, base/head identifiers, and agent-authored diff;
- linked issues or requests;
- PR reviews, inline review comments, and conversation comments;
- CI checks and commit statuses;
- commit chronology and minimum attribution needed to distinguish authorship;
- later-state evidence when an existing raw artifact supports it; and
- raw execution commands, exit codes, timestamps, logs, and test sources from the prior pilot.

Every evidence-bearing object has a stable neutral ID such as `ISSUE_01`, `PR_DIFF`, `REVIEW_03`, `CI_02`, `COMMIT_04`, `EXEC_BASE_LOG`, `EXEC_AGENT_LOG`, or `EXEC_LATER_LOG`.

## Excluded information

Packets exclude:

- `source_agent` by default (it remains in `data/pr_manifest.csv`);
- prior outcome classifications, failure-pattern labels, verification interpretations, consensus labels, and adjudications;
- fields or filenames containing outcome signals such as “gold,” “verified,” or “reclassified”;
- generated interpretations of raw execution results; and
- live web data fetched during review.

Commit author/committer identity is retained only as technical attribution. Raw execution state `corrected` is exposed neutrally as `later`/`EXEC_LATER_LOG`; no field says whether it proves a failure.

## Maintainer-only source boundary

The one-time builder used by the maintainer reads a strict allowlist under the canonical AIDev project:

- `data/raw/*.parquet` for PR, issue, comment, review, commit, and timeline facts;
- `data/cache/github/<repo>__<pr>/` for cached pull metadata, diffs, checks, and statuses;
- `data/execution_logs/<repo>__<pr>/` for factual execution logs and reconstruction identifiers; and
- `data/execution_tests/<repo>__<pr>/` for existing test source files.

It does not read AIDev `analysis/`, `data/processed/`, `data/review/`, classification tables, or pilot reports. It never writes to the AIDev project and performs no network requests. Reviewers receive the resulting committed packets and do not need access to any of these source paths.

## Freeze manifest

`data/evidence_snapshot_manifest.json` records one entry per case with packet path, SHA-256, sorted source files, build timestamp, and evidence-builder Git SHA. Packet JSON is serialized deterministically. Rebuilding may change the timestamp manifest, but identical packet inputs produce identical packet bytes and hashes.

Review metadata records the SHA-256 of the complete snapshot manifest. Both reviewers must therefore attest to the same set of packet hashes.

## Availability semantics

The `availability` object names each evidence category as `AVAILABLE` or `UNAVAILABLE`. An unavailable category is missing from the frozen source set; it is not evidence that the real-world event never occurred.
