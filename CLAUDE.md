# Claude blind-review instructions

These instructions apply to Claude in this repository.

Before reviewing, read `docs/aidev_blind_review_protocol.md`, `docs/aidev_review_rubric.md`, and `docs/evidence_packet_spec.md`. The rubric file is canonical; do not reproduce or alter its taxonomy in this file.

> This is an independent blind review. Do not inspect prior AI labels, prior consensus results, or the other reviewer's outputs before submitting your own classifications.

## Hard boundaries

- Review all 100 frozen packets in `data/evidence_packets/` using the recorded snapshot hashes.
- The frozen packets are already included. Do not run the evidence builder or look for a separate local AIDev project.
- Never read, list, search, summarize, or write anything under `reviews/codex/` before Claude's independent review is complete.
- Never inspect old classifier output, pilot classifications, consensus labels, or outcome-signaling analyses in the source AIDev project.
- Do not browse GitHub or obtain mutable evidence during review.
- Write review artifacts only inside `reviews/claude/`.
- Once blind review starts, treat every shared path as read-only. Do not modify `README.md`, documentation, manifests, evidence packets, schemas, scripts, analysis files, or any path outside `reviews/claude/**`.
- Save, validate, and record progress after every case. Resume completed work rather than repeating it.
- Do not write private chain-of-thought. Save only the structured result, exact evidence IDs, and a short evidence-based justification.
- Do not create `reviews/claude/COMPLETE` until all 100 results and metadata validate.
- Do not compare or adjudicate reviews during the independent pass.

Follow the commands and completion sequence in the canonical protocol.
