"""Build the strict RQ1 primary AIDev dataset.

GATED: this script refuses to run until the pattern-family taxonomy has been
reviewed, approved, and frozen in analysis/taxonomy/frozen_failure_taxonomy_v1.md.
The proposed mapping alone is not sufficient.

Inclusion criteria (primary corpus):
    1. technical_defect_consensus == BOTH_YES
    2. code_state_consensus_eligible (both scopes in {CODE_STATE, BOTH})
    3. both reviewers assigned a technical pattern and their broad pattern
       families agree under the frozen mapping

Pattern-family disagreements are never forced into consensus; excluded cases
remain available in aidev_consensus_code_state_cases.parquet.

Output:
    data/derived/aidev_rq1_primary_cases.parquet

Run after scripts/analyze_dual_reviews.py and scripts/apply_pattern_families.py.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parent.parent
FROZEN_TAXONOMY = REPO_ROOT / "analysis" / "taxonomy" / "frozen_failure_taxonomy_v1.md"
DERIVED_DIR = REPO_ROOT / "data" / "derived"

# Ordered from most to least externally verifiable (rubric provenance order).
VERIFICATION_ORDER = [
    "EXECUTION_VERIFIED",
    "CI_VERIFIED",
    "HUMAN_CORRECTION_VERIFIED",
    "REVIEW_EVIDENCE",
    "LLM_INFERRED",
    "UNCLEAR_VERIFICATION",
]


def strongest_verification(a: str, b: str) -> str:
    return min(a, b, key=VERIFICATION_ORDER.index)


def main() -> None:
    if not FROZEN_TAXONOMY.exists():
        raise SystemExit(
            "REFUSING TO RUN: analysis/taxonomy/frozen_failure_taxonomy_v1.md "
            "does not exist. The RQ1 primary dataset may only be built from a "
            "reviewed and frozen taxonomy."
        )

    joined = pd.read_parquet(DERIVED_DIR / "aidev_dual_review_joined.parquet")
    if "codex_pattern_family" not in joined.columns:
        raise SystemExit("run scripts/apply_pattern_families.py first")

    primary = joined[
        (joined["technical_defect_consensus"] == "BOTH_YES")
        & joined["code_state_consensus_eligible"]
        & (joined["codex_pattern"] != "UNASSIGNED")
        & (joined["claude_pattern"] != "UNASSIGNED")
        & joined["pattern_family_agreement"]
    ].copy()

    primary["codex_fine_pattern"] = primary["codex_pattern"]
    primary["claude_fine_pattern"] = primary["claude_pattern"]
    primary["consensus_pattern_family"] = primary["codex_pattern_family"]
    primary["verification_summary"] = [
        f"codex={c}|claude={l}|strongest={strongest_verification(c, l)}"
        for c, l in zip(
            primary["codex_verification"], primary["claude_verification"]
        )
    ]

    out = DERIVED_DIR / "aidev_rq1_primary_cases.parquet"
    primary.to_parquet(out, index=False)

    meta_path = DERIVED_DIR / "DERIVATION_METADATA.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    meta["datasets"]["aidev_rq1_primary_cases.parquet"] = int(len(primary))
    meta["sources"]["frozen_taxonomy_sha256"] = hashlib.sha256(
        FROZEN_TAXONOMY.read_bytes()
    ).hexdigest()
    meta_path.write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")

    print(f"aidev_rq1_primary_cases.parquet: {len(primary)} cases")
    print(
        primary.groupby("consensus_pattern_family")
        .size()
        .sort_values(ascending=False)
        .to_string()
    )


if __name__ == "__main__":
    sys.exit(main())
