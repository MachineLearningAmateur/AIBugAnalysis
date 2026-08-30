"""Apply the proposed pattern-family mapping to the joined dual-review data.

The mapping is applied deterministically to BOTH reviewers' original
fine-grained labels. Neither reviewer re-classifies anything; the original
fine-grained labels are preserved in every dataset alongside the derived
family columns.

Inputs:
    analysis/taxonomy/proposed_pattern_families.yaml
    data/derived/aidev_dual_review_joined.parquet          (from analyze_dual_reviews.py)

Outputs (rewritten in place with added family columns):
    data/derived/aidev_dual_review_joined.parquet
    data/derived/aidev_consensus_technical_cases.parquet
    data/derived/aidev_disputed_technical_cases.parquet
    data/derived/aidev_consensus_code_state_cases.parquet

Outputs (new):
    analysis/dual_review/pattern_family_confusion.csv
    analysis/dual_review/pattern_family_disagreements.csv

Updated:
    analysis/dual_review/agreement_metrics.json   (adds pattern_family sections)
    data/derived/DERIVATION_METADATA.json         (adds mapping provenance)

Run scripts/analyze_dual_reviews.py first; this script must run after it.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pandas as pd
import yaml
from sklearn.metrics import cohen_kappa_score

REPO_ROOT = Path(__file__).resolve().parent.parent
MAPPING_PATH = REPO_ROOT / "analysis" / "taxonomy" / "proposed_pattern_families.yaml"
DERIVED_DIR = REPO_ROOT / "data" / "derived"
DUAL_DIR = REPO_ROOT / "analysis" / "dual_review"

FINE_LABELS = {
    "masked_symptom_instead_of_fixing",
    "false_premise_about_existing_code",
    "incomplete_change_propagation",
    "misdiagnosed_root_cause",
    "broke_existing_contract_or_behavior",
    "disproportionate_or_duplicative_solution",
    "vacuous_verification",
    "violated_project_constraint_or_convention",
    "unverified_trial_and_error",
    "wrong_baseline_or_branch",
    "OTHER_TECHNICAL_PATTERN",
}

DATASETS = [
    "aidev_dual_review_joined.parquet",
    "aidev_consensus_technical_cases.parquet",
    "aidev_disputed_technical_cases.parquet",
    "aidev_consensus_code_state_cases.parquet",
]


def load_mapping() -> dict[str, str]:
    families = yaml.safe_load(MAPPING_PATH.read_text(encoding="utf-8"))
    fine_to_family: dict[str, str] = {}
    for family, fines in families.items():
        for fine in fines:
            if fine in fine_to_family:
                raise SystemExit(f"label {fine} mapped to two families")
            fine_to_family[fine] = family
    missing = FINE_LABELS - fine_to_family.keys()
    extra = fine_to_family.keys() - FINE_LABELS
    if missing or extra:
        raise SystemExit(f"mapping mismatch: missing={sorted(missing)} extra={sorted(extra)}")
    fine_to_family["UNASSIGNED"] = "UNASSIGNED"
    return fine_to_family


def main() -> None:
    fine_to_family = load_mapping()

    frames: dict[str, pd.DataFrame] = {}
    for name in DATASETS:
        df = pd.read_parquet(DERIVED_DIR / name)
        df["codex_pattern_family"] = df["codex_pattern"].map(fine_to_family)
        df["claude_pattern_family"] = df["claude_pattern"].map(fine_to_family)
        df["pattern_family_agreement"] = (
            df["codex_pattern_family"] == df["claude_pattern_family"]
        )
        df.to_parquet(DERIVED_DIR / name, index=False)
        frames[name] = df

    joined = frames["aidev_dual_review_joined.parquet"]
    both = joined[
        (joined["codex_pattern"] != "UNASSIGNED")
        & (joined["claude_pattern"] != "UNASSIGNED")
    ]

    confusion = pd.crosstab(
        both["codex_pattern_family"], both["claude_pattern_family"]
    ).sort_index(axis=0).sort_index(axis=1)
    confusion.index.name = "codex"
    confusion.columns.name = "claude"
    confusion.to_csv(DUAL_DIR / "pattern_family_confusion.csv", lineterminator="\n")

    remaining = both[~both["pattern_family_agreement"]][
        [
            "case_id",
            "repo",
            "pr_number",
            "codex_pattern",
            "claude_pattern",
            "codex_pattern_family",
            "claude_pattern_family",
            "codex_scope",
            "claude_scope",
        ]
    ]
    remaining.to_csv(
        DUAL_DIR / "pattern_family_disagreements.csv",
        index=False,
        lineterminator="\n",
    )

    metrics_path = DUAL_DIR / "agreement_metrics.json"
    metrics = json.loads(metrics_path.read_text(encoding="utf-8"))
    fine_agree = int(both["pattern_exact_agreement"].sum())
    family_agree = int(both["pattern_family_agreement"].sum())
    metrics["pattern_family_both_assigned"] = {
        "mapping": "analysis/taxonomy/proposed_pattern_families.yaml",
        "mapping_status": "PROPOSED_DRAFT_NOT_FROZEN",
        "n": int(len(both)),
        "exact_agreement": family_agree,
        "rate": float(both["pattern_family_agreement"].mean()),
        "cohen_kappa": float(
            cohen_kappa_score(
                both["codex_pattern_family"], both["claude_pattern_family"]
            )
        ),
        "fine_grained_agreement_for_reference": fine_agree,
        "disagreements_resolved_by_mapping": family_agree - fine_agree,
        "remaining_disagreement_case_ids": sorted(remaining["case_id"]),
    }
    metrics_path.write_text(
        json.dumps(metrics, indent=2) + "\n", encoding="utf-8"
    )

    meta_path = DERIVED_DIR / "DERIVATION_METADATA.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    meta["taxonomy_version"] = "proposed_pattern_families (draft, not frozen)"
    meta["sources"]["pattern_family_mapping_sha256"] = hashlib.sha256(
        MAPPING_PATH.read_bytes()
    ).hexdigest()
    meta_path.write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")

    print(json.dumps(metrics["pattern_family_both_assigned"], indent=2))


if __name__ == "__main__":
    sys.exit(main())
