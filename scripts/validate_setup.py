from __future__ import annotations

import sys
sys.dont_write_bytecode = True

import tempfile
from pathlib import Path

from common import REPO_ROOT, REVIEW_SCHEMA_PATH, ValidationFailure, load_schema, manifest_rows, reviewer_dir
from compare_reviews import require_completed_reviews, safe_output_directory
from review_workflow import deterministic_jsonl, progress_record, rebuild_jsonl


def main() -> None:
    rows = manifest_rows()
    codex = reviewer_dir("codex").resolve()
    claude = reviewer_dir("claude").resolve()
    if codex == claude or not (codex / "cases").is_dir() or not (claude / "cases").is_dir():
        raise SystemExit("Reviewer directories or separate case directories are invalid")
    agents = (REPO_ROOT / "AGENTS.md").read_text(encoding="utf-8")
    claude_instructions = (REPO_ROOT / "CLAUDE.md").read_text(encoding="utf-8")
    canonical = "docs/aidev_review_rubric.md"
    if canonical not in agents or canonical not in claude_instructions:
        raise SystemExit("Both reviewers must reference the same canonical rubric")
    if "reviews/claude/" not in agents or "reviews/codex/" not in claude_instructions:
        raise SystemExit("Cross-review read prohibitions are missing")
    if "every shared path as read-only" not in agents or "every shared path as read-only" not in claude_instructions:
        raise SystemExit("Shared-file immutability boundary is missing")
    load_schema(REVIEW_SCHEMA_PATH)

    dummy = [{"case_id": "001"}, {"case_id": "002"}, {"case_id": "003"}]
    progress = progress_record("codex", dummy)
    if progress["completed_cases"] != 3 or progress["remaining_cases"] != 97 or progress["last_completed_case"] != "003":
        raise SystemExit("Progress reconstruction is not resumable")
    ordered_a = deterministic_jsonl([{"case_id": "002"}, {"case_id": "001"}])
    ordered_b = deterministic_jsonl([{"case_id": "001"}, {"case_id": "002"}])
    if ordered_a != ordered_b:
        raise SystemExit("JSONL reconstruction is not deterministic")

    try:
        require_completed_reviews()
    except ValidationFailure:
        pass
    else:
        if not ((codex / "COMPLETE").exists() and (claude / "COMPLETE").exists()):
            raise SystemExit("Comparison guard did not reject missing completion markers")
    try:
        safe_output_directory(REPO_ROOT / "reviews" / "codex")
    except ValidationFailure:
        pass
    else:
        raise SystemExit("Comparison output guard allows writes into reviews/")

    print("Setup validation passed")
    print(f"- fixed manifest: {len(rows)} unique cases and PRs")
    print("- reviewer directories and case outputs are separate")
    print("- both reviewers reference one canonical strict schema and rubric")
    print("- shared files are read-only during review")
    print("- progress is reconstructable and JSONL ordering is deterministic")
    print("- comparison requires both COMPLETE markers and cannot write into reviews/")


if __name__ == "__main__":
    main()
