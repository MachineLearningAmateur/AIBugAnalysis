"""Join the two sealed independent AIDev reviews and derive agreement artifacts.

Inputs (immutable, never written):
    reviews/codex/review_results.jsonl
    reviews/claude/review_results.jsonl
    data/pr_manifest.csv

Outputs:
    data/derived/aidev_dual_review_joined.parquet
    data/derived/aidev_consensus_technical_cases.parquet
    data/derived/aidev_disputed_technical_cases.parquet
    data/derived/aidev_consensus_code_state_cases.parquet
    data/derived/DERIVATION_METADATA.json
    analysis/dual_review/outcome_disagreements.csv
    analysis/dual_review/pattern_disagreements.csv
    analysis/dual_review/pattern_disagreement_pairs.csv
    analysis/dual_review/outcome_confusion.csv
    analysis/dual_review/pattern_confusion.csv
    analysis/dual_review/verification_confusion.csv
    analysis/dual_review/scope_confusion.csv
    analysis/dual_review/agreement_metrics.json

The script is deterministic: rerunning it from the immutable inputs regenerates
every output byte-for-byte except the generation timestamp in the metadata file.

Definitions:
- technical_defect_evidence is true for outcome TECHNICAL_FAILURE_EVIDENCE or
  MERGED_AFTER_HUMAN_CORRECTION, false otherwise.
- technical_defect_consensus is BOTH_YES / BOTH_NO / DISPUTED.
- code_state_consensus_eligible is true when technical_defect_consensus is
  BOTH_YES and each reviewer's failure_scope is CODE_STATE or BOTH
  (CODE_STATE vs BOTH counts as compatible; REPAIR_PROCESS or UNKNOWN on
  either side excludes the case from the primary bug-state comparison).
- The evidence_overstated audit field exhibited systematic reviewer
  interpretation divergence (Codex: 51 YES / 31 NO / 18 UNCLEAR; Claude:
  100 NO) and is excluded from all downstream analysis. It is preserved
  verbatim in the joined dataset for provenance only.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
from sklearn.metrics import cohen_kappa_score

REPO_ROOT = Path(__file__).resolve().parent.parent
CODEX_RESULTS = REPO_ROOT / "reviews" / "codex" / "review_results.jsonl"
CLAUDE_RESULTS = REPO_ROOT / "reviews" / "claude" / "review_results.jsonl"
PR_MANIFEST = REPO_ROOT / "data" / "pr_manifest.csv"
RUBRIC = REPO_ROOT / "docs" / "aidev_review_rubric.md"
SNAPSHOT_MANIFEST = REPO_ROOT / "data" / "evidence_snapshot_manifest.json"

DERIVED_DIR = REPO_ROOT / "data" / "derived"
DUAL_DIR = REPO_ROOT / "analysis" / "dual_review"

TECHNICAL_DEFECT_OUTCOMES = {
    "TECHNICAL_FAILURE_EVIDENCE",
    "MERGED_AFTER_HUMAN_CORRECTION",
}
CODE_STATE_COMPATIBLE_SCOPES = {"CODE_STATE", "BOTH"}

REVIEW_FIELDS = [
    "outcome_classification",
    "failure_pattern",
    "failure_scope",
    "verification_level",
    "outcome_confidence",
    "pattern_confidence",
    "evidence_strength",
    "test_issue_alignment",
    "human_correction",
    "evidence_overstated",
    "proposed_other_pattern",
    "supporting_evidence_ids",
    "reasoning_summary",
]

RENAME = {
    "outcome_classification": "outcome",
    "failure_pattern": "pattern",
    "failure_scope": "scope",
    "verification_level": "verification",
}


def load_review(path: Path, prefix: str) -> pd.DataFrame:
    rows = []
    with path.open(encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    df = pd.DataFrame(rows)
    if df["case_id"].duplicated().any():
        dupes = sorted(df.loc[df["case_id"].duplicated(), "case_id"])
        raise SystemExit(f"{path}: duplicate case_ids {dupes}")
    if len(df) != 100:
        raise SystemExit(f"{path}: expected 100 rows, found {len(df)}")
    keep = ["case_id"] + REVIEW_FIELDS
    df = df[keep].copy()
    renamed = {f: f"{prefix}_{RENAME.get(f, f)}" for f in REVIEW_FIELDS}
    return df.rename(columns=renamed)


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def git_head(repo: Path) -> str:
    out = subprocess.run(
        ["git", "-C", str(repo), "rev-parse", "HEAD"],
        capture_output=True,
        text=True,
        check=True,
    )
    return out.stdout.strip()


def kappa(a: pd.Series, b: pd.Series) -> float:
    return float(cohen_kappa_score(a, b))


def confusion(df: pd.DataFrame, codex_col: str, claude_col: str) -> pd.DataFrame:
    table = pd.crosstab(df[codex_col], df[claude_col], dropna=False)
    table = table.sort_index(axis=0).sort_index(axis=1)
    table.index.name = "codex"
    table.columns.name = "claude"
    return table


def evidence_ids_to_str(ids: object) -> str:
    if isinstance(ids, list):
        return ";".join(ids)
    return ""


def main() -> None:
    DERIVED_DIR.mkdir(parents=True, exist_ok=True)
    DUAL_DIR.mkdir(parents=True, exist_ok=True)

    codex = load_review(CODEX_RESULTS, "codex")
    claude = load_review(CLAUDE_RESULTS, "claude")

    codex_ids = set(codex["case_id"])
    claude_ids = set(claude["case_id"])
    if codex_ids != claude_ids:
        raise SystemExit(
            "case_id sets differ: "
            f"codex-only={sorted(codex_ids - claude_ids)} "
            f"claude-only={sorted(claude_ids - codex_ids)}"
        )

    manifest = pd.read_csv(
        PR_MANIFEST, dtype={"case_id": str, "pr_number": "int64"}
    )
    if len(manifest) != 100 or manifest["case_id"].duplicated().any():
        raise SystemExit("pr_manifest.csv must contain 100 unique case_ids")
    if set(manifest["case_id"]) != codex_ids:
        raise SystemExit("pr_manifest.csv case_ids do not match review case_ids")

    df = manifest.merge(codex, on="case_id", validate="one_to_one")
    df = df.merge(claude, on="case_id", validate="one_to_one")
    if len(df) != 100:
        raise SystemExit(f"joined table has {len(df)} rows, expected 100")
    df = df.sort_values("case_id").reset_index(drop=True)

    # Exact-agreement flags.
    df["outcome_exact_agreement"] = df["codex_outcome"] == df["claude_outcome"]
    df["pattern_exact_agreement"] = df["codex_pattern"] == df["claude_pattern"]
    df["scope_exact_agreement"] = df["codex_scope"] == df["claude_scope"]
    df["verification_exact_agreement"] = (
        df["codex_verification"] == df["claude_verification"]
    )

    # Technical-defect binary judgment and consensus.
    df["codex_technical_defect"] = df["codex_outcome"].isin(
        TECHNICAL_DEFECT_OUTCOMES
    )
    df["claude_technical_defect"] = df["claude_outcome"].isin(
        TECHNICAL_DEFECT_OUTCOMES
    )
    df["technical_defect_consensus"] = "DISPUTED"
    df.loc[
        df["codex_technical_defect"] & df["claude_technical_defect"],
        "technical_defect_consensus",
    ] = "BOTH_YES"
    df.loc[
        ~df["codex_technical_defect"] & ~df["claude_technical_defect"],
        "technical_defect_consensus",
    ] = "BOTH_NO"

    # Code-state consensus rule (documented in the module docstring).
    df["code_state_consensus_eligible"] = (
        (df["technical_defect_consensus"] == "BOTH_YES")
        & df["codex_scope"].isin(CODE_STATE_COMPATIBLE_SCOPES)
        & df["claude_scope"].isin(CODE_STATE_COMPATIBLE_SCOPES)
    )

    # Derived datasets.
    df.to_parquet(DERIVED_DIR / "aidev_dual_review_joined.parquet", index=False)
    consensus = df[df["technical_defect_consensus"] == "BOTH_YES"]
    consensus.to_parquet(
        DERIVED_DIR / "aidev_consensus_technical_cases.parquet", index=False
    )
    disputed = df[df["technical_defect_consensus"] == "DISPUTED"]
    disputed.to_parquet(
        DERIVED_DIR / "aidev_disputed_technical_cases.parquet", index=False
    )
    code_state = df[df["code_state_consensus_eligible"]]
    code_state.to_parquet(
        DERIVED_DIR / "aidev_consensus_code_state_cases.parquet", index=False
    )

    # Disagreement listings.
    csv_evidence_cols = [
        "codex_supporting_evidence_ids",
        "claude_supporting_evidence_ids",
    ]

    outcome_dis = df[~df["outcome_exact_agreement"]][
        [
            "case_id",
            "repo",
            "pr_number",
            "codex_outcome",
            "claude_outcome",
            "codex_scope",
            "claude_scope",
            "codex_verification",
            "claude_verification",
            "codex_reasoning_summary",
            "claude_reasoning_summary",
        ]
        + csv_evidence_cols
    ].copy()
    for col in csv_evidence_cols:
        outcome_dis[col] = outcome_dis[col].map(evidence_ids_to_str)
    outcome_dis.to_csv(
        DUAL_DIR / "outcome_disagreements.csv", index=False, lineterminator="\n"
    )

    both_pattern = df[
        (df["codex_pattern"] != "UNASSIGNED")
        & (df["claude_pattern"] != "UNASSIGNED")
    ]
    pattern_dis = both_pattern[~both_pattern["pattern_exact_agreement"]][
        [
            "case_id",
            "repo",
            "pr_number",
            "codex_pattern",
            "claude_pattern",
            "codex_scope",
            "claude_scope",
            "codex_reasoning_summary",
            "claude_reasoning_summary",
        ]
        + csv_evidence_cols
    ].copy()
    for col in csv_evidence_cols:
        pattern_dis[col] = pattern_dis[col].map(evidence_ids_to_str)
    pattern_dis.to_csv(
        DUAL_DIR / "pattern_disagreements.csv", index=False, lineterminator="\n"
    )

    pairs = (
        pattern_dis.groupby(["codex_pattern", "claude_pattern"])
        .size()
        .reset_index(name="count")
        .sort_values(
            ["count", "codex_pattern", "claude_pattern"],
            ascending=[False, True, True],
        )
    )
    pairs.to_csv(
        DUAL_DIR / "pattern_disagreement_pairs.csv",
        index=False,
        lineterminator="\n",
    )

    # Confusion matrices.
    confusion(df, "codex_outcome", "claude_outcome").to_csv(
        DUAL_DIR / "outcome_confusion.csv", lineterminator="\n"
    )
    confusion(both_pattern, "codex_pattern", "claude_pattern").to_csv(
        DUAL_DIR / "pattern_confusion.csv", lineterminator="\n"
    )
    confusion(df, "codex_verification", "claude_verification").to_csv(
        DUAL_DIR / "verification_confusion.csv", lineterminator="\n"
    )
    confusion(df, "codex_scope", "claude_scope").to_csv(
        DUAL_DIR / "scope_confusion.csv", lineterminator="\n"
    )

    # Agreement metrics.
    tech_binary_agree = (
        df["codex_technical_defect"] == df["claude_technical_defect"]
    )
    metrics = {
        "n_cases": int(len(df)),
        "outcome": {
            "exact_agreement": int(df["outcome_exact_agreement"].sum()),
            "rate": float(df["outcome_exact_agreement"].mean()),
            "cohen_kappa": kappa(df["codex_outcome"], df["claude_outcome"]),
        },
        "technical_defect_binary": {
            "exact_agreement": int(tech_binary_agree.sum()),
            "rate": float(tech_binary_agree.mean()),
            "cohen_kappa": kappa(
                df["codex_technical_defect"], df["claude_technical_defect"]
            ),
            "both_yes": int((df["technical_defect_consensus"] == "BOTH_YES").sum()),
            "both_no": int((df["technical_defect_consensus"] == "BOTH_NO").sum()),
            "disputed": int(
                (df["technical_defect_consensus"] == "DISPUTED").sum()
            ),
        },
        "pattern_both_assigned": {
            "n": int(len(both_pattern)),
            "exact_agreement": int(both_pattern["pattern_exact_agreement"].sum()),
            "rate": float(both_pattern["pattern_exact_agreement"].mean()),
            "cohen_kappa": kappa(
                both_pattern["codex_pattern"], both_pattern["claude_pattern"]
            ),
        },
        "scope_all_cases": {
            "exact_agreement": int(df["scope_exact_agreement"].sum()),
            "rate": float(df["scope_exact_agreement"].mean()),
            "cohen_kappa": kappa(df["codex_scope"], df["claude_scope"]),
        },
        "scope_consensus_technical": {
            "n": int(len(consensus)),
            "exact_agreement": int(consensus["scope_exact_agreement"].sum()),
            "rate": float(consensus["scope_exact_agreement"].mean()),
            "cohen_kappa": kappa(
                consensus["codex_scope"], consensus["claude_scope"]
            ),
        },
        "verification_all_cases": {
            "exact_agreement": int(df["verification_exact_agreement"].sum()),
            "rate": float(df["verification_exact_agreement"].mean()),
            "cohen_kappa": kappa(
                df["codex_verification"], df["claude_verification"]
            ),
        },
        "code_state_consensus": {
            "eligible": int(df["code_state_consensus_eligible"].sum()),
            "rule": (
                "technical_defect_consensus == BOTH_YES and both scopes in "
                "{CODE_STATE, BOTH}"
            ),
        },
        "excluded_fields": {
            "evidence_overstated": (
                "The evidence_overstated audit field exhibited systematic "
                "reviewer interpretation divergence and was excluded from "
                "subsequent analyses."
            ),
            "confidence_fields": (
                "outcome_confidence, pattern_confidence, and "
                "evidence_strength are preserved descriptively only; the two "
                "reviewers used the HIGH/MEDIUM/LOW scales differently and "
                "the values are not treated as calibrated probabilities."
            ),
        },
    }
    (DUAL_DIR / "agreement_metrics.json").write_text(
        json.dumps(metrics, indent=2) + "\n", encoding="utf-8"
    )

    # Provenance metadata.
    metadata = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "git_commit": git_head(REPO_ROOT),
        "script": "scripts/analyze_dual_reviews.py",
        "taxonomy_version": None,
        "sources": {
            "codex_review_results_sha256": sha256_file(CODEX_RESULTS),
            "claude_review_results_sha256": sha256_file(CLAUDE_RESULTS),
            "pr_manifest_sha256": sha256_file(PR_MANIFEST),
            "rubric_sha256": sha256_file(RUBRIC),
            "evidence_snapshot_manifest_sha256": sha256_file(SNAPSHOT_MANIFEST),
        },
        "datasets": {
            "aidev_dual_review_joined.parquet": int(len(df)),
            "aidev_consensus_technical_cases.parquet": int(len(consensus)),
            "aidev_disputed_technical_cases.parquet": int(len(disputed)),
            "aidev_consensus_code_state_cases.parquet": int(len(code_state)),
        },
    }
    (DERIVED_DIR / "DERIVATION_METADATA.json").write_text(
        json.dumps(metadata, indent=2) + "\n", encoding="utf-8"
    )

    print(json.dumps(metrics, indent=2))


if __name__ == "__main__":
    sys.exit(main())
