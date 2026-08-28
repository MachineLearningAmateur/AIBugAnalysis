from __future__ import annotations

import sys
sys.dont_write_bytecode = True

import argparse
from pathlib import Path

from common import ValidationFailure, read_json, reviewer_dir
from review_workflow import collect_case_results, validate_case, validate_jsonl, validate_metadata


def validate_directory(reviewer: str, require_complete: bool) -> None:
    directory = reviewer_dir(reviewer)
    metadata = validate_metadata(reviewer, require_complete=require_complete)
    results = collect_case_results(directory, require_all=require_complete)
    if (directory / "review_results.jsonl").exists() or require_complete:
        validate_jsonl(directory / "review_results.jsonl", results)
    marker = directory / "COMPLETE"
    if require_complete and not marker.is_file():
        raise ValidationFailure(f"Missing completion marker: {marker}")
    if not require_complete and marker.exists():
        raise ValidationFailure("Completion marker exists; use --require-complete to validate sealed output")
    print(f"Validated {reviewer} review output: {len(results)} cases; complete={require_complete}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate one case or a complete/in-progress reviewer output")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--case", type=Path)
    group.add_argument("--reviewer", choices=["codex", "claude"])
    parser.add_argument("--require-complete", action="store_true")
    args = parser.parse_args()
    try:
        if args.case:
            result = read_json(args.case)
            validate_case(result, args.case.stem)
            print(f"Validated case result {result['case_id']}")
        else:
            validate_directory(args.reviewer, args.require_complete)
    except (ValidationFailure, FileNotFoundError) as exc:
        raise SystemExit(str(exc)) from exc


if __name__ == "__main__":
    main()
