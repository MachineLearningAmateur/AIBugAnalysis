from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import compare_reviews
from common import REVIEW_SCHEMA_PATH, ValidationFailure, load_schema, manifest_rows, reviewer_dir
from review_workflow import deterministic_jsonl, progress_record, rebuild_jsonl


class SetupTests(unittest.TestCase):
    def test_manifest_is_fixed_unique_100(self) -> None:
        rows = manifest_rows()
        self.assertEqual(100, len(rows))
        self.assertEqual(100, len({row["case_id"] for row in rows}))
        self.assertEqual(100, len({(row["repo"], row["pr_number"]) for row in rows}))

    def test_reviewer_directories_are_separate(self) -> None:
        codex = reviewer_dir("codex").resolve()
        claude = reviewer_dir("claude").resolve()
        self.assertNotEqual(codex, claude)
        self.assertTrue((codex / "cases").is_dir())
        self.assertTrue((claude / "cases").is_dir())

    def test_one_canonical_rubric_and_schema(self) -> None:
        agents = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
        claude = (ROOT / "CLAUDE.md").read_text(encoding="utf-8")
        for contents in (agents, claude):
            self.assertIn("docs/aidev_review_rubric.md", contents)
            self.assertIn("every shared path as read-only", contents)
        self.assertIsInstance(load_schema(REVIEW_SCHEMA_PATH), dict)

    def test_progress_can_be_reconstructed_for_resume(self) -> None:
        results = [{"case_id": f"{index:03d}"} for index in range(1, 38)]
        progress = progress_record("codex", results)
        self.assertEqual(37, progress["completed_cases"])
        self.assertEqual("037", progress["last_completed_case"])
        self.assertEqual(63, progress["remaining_cases"])
        self.assertEqual("IN_PROGRESS", progress["status"])

    def test_jsonl_rebuild_is_deterministic(self) -> None:
        left = [{"case_id": "002", "value": "b"}, {"case_id": "001", "value": "a"}]
        right = list(reversed(left))
        self.assertEqual(deterministic_jsonl(left), deterministic_jsonl(right))
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            first = rebuild_jsonl(directory, left).read_bytes()
            second = rebuild_jsonl(directory, right).read_bytes()
            self.assertEqual(first, second)

    def test_comparison_refuses_without_both_markers(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            (base / "codex").mkdir()
            (base / "claude").mkdir()
            with patch.object(compare_reviews, "reviewer_dir", side_effect=lambda reviewer: base / reviewer):
                with self.assertRaises(ValidationFailure):
                    compare_reviews.require_completed_reviews()
                (base / "codex" / "COMPLETE").write_text("ok", encoding="utf-8")
                with self.assertRaises(ValidationFailure):
                    compare_reviews.require_completed_reviews()

    def test_comparison_never_writes_to_reviewer_directory(self) -> None:
        with self.assertRaises(ValidationFailure):
            compare_reviews.safe_output_directory(ROOT / "reviews" / "codex")


if __name__ == "__main__":
    unittest.main()
