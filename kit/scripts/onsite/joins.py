"""Join feasibility and inflation tests."""

from __future__ import annotations

import pandas as pd

from scripts.onsite.constants import (
    JOIN_PASS_RATE,
    MASTER_JOIN_KEYS,
    SUPPLY_JOIN_KEYS,
    TWO_KEY_INFLATION_FLAG,
    UDI_INFLATION_FLAG,
)
from scripts.onsite.keys import (
    apply_key_clean,
    apply_key_clean_numeric,
    clean_key_series,
)
from scripts.onsite.schema import CheckResult


def _merge_count(
    supply: pd.DataFrame,
    master: pd.DataFrame,
    left_keys: list[str],
    right_keys: list[str],
) -> tuple[int, int, float]:
    supply_n = len(supply)
    if supply_n == 0:
        return 0, 0, 0.0

    left = apply_key_clean(supply, left_keys)
    right = apply_key_clean(master, right_keys)

    merged = left.merge(
        right.drop_duplicates(subset=right_keys),
        left_on=left_keys,
        right_on=right_keys,
        how="inner",
    )
    matched = len(merged)
    rate = matched / supply_n
    return matched, supply_n, rate


def run_join_checks(supply: pd.DataFrame, master: pd.DataFrame) -> list[CheckResult]:
    results: list[CheckResult] = []

    # Naive join (before clean) for documentation
    naive_keys_l = list(SUPPLY_JOIN_KEYS)
    naive_keys_r = list(MASTER_JOIN_KEYS)
    if all(c in supply.columns for c in naive_keys_l) and all(
        c in master.columns for c in naive_keys_r
    ):
        raw_l = supply[naive_keys_l].astype(str)
        raw_r = master[naive_keys_r].astype(str)
        naive_merged = raw_l.merge(
            raw_r.drop_duplicates(),
            left_on=naive_keys_l,
            right_on=naive_keys_r,
            how="inner",
        )
        naive_rate = len(naive_merged) / max(len(supply), 1)
        results.append(
            CheckResult(
                name="naive_join_before_clean",
                status="FLAG" if naive_rate < JOIN_PASS_RATE else "PASS",
                detail=f"Naive string join match rate: {naive_rate:.2%}",
                metrics={"match_rate": naive_rate, "matched": len(naive_merged)},
            )
        )

    matched, supply_n, rate = _merge_count(
        supply, master, list(SUPPLY_JOIN_KEYS), list(MASTER_JOIN_KEYS)
    )
    status = "PASS" if rate >= JOIN_PASS_RATE else "FAIL"
    results.append(
        CheckResult(
            name="composite_3key_join",
            status=status,
            detail=f"3-key join: {matched:,} / {supply_n:,} rows ({rate:.2%}) after key clean",
            metrics={"matched": matched, "supply_rows": supply_n, "match_rate": rate},
        )
    )

    # Numeric-normalized join (leading-zero / text-vs-number recovery)
    if all(c in supply.columns for c in SUPPLY_JOIN_KEYS) and all(
        c in master.columns for c in MASTER_JOIN_KEYS
    ):
        left_n = apply_key_clean_numeric(supply, list(SUPPLY_JOIN_KEYS))
        right_n = apply_key_clean_numeric(master, list(MASTER_JOIN_KEYS))
        merged_n = left_n.merge(
            right_n.drop_duplicates(subset=list(MASTER_JOIN_KEYS)),
            left_on=list(SUPPLY_JOIN_KEYS),
            right_on=list(MASTER_JOIN_KEYS),
            how="inner",
        )
        numeric_rate = len(merged_n) / max(supply_n, 1)
        lift = numeric_rate - rate
        results.append(
            CheckResult(
                name="numeric_normalized_join",
                status="FLAG" if lift > 0.01 else "PASS",
                detail=(
                    f"Numeric-normalized 3-key join: {len(merged_n):,} / {supply_n:,} "
                    f"({numeric_rate:.2%}); lift vs string-clean={lift:.2%}"
                ),
                metrics={
                    "matched": len(merged_n),
                    "match_rate": numeric_rate,
                    "lift_vs_string_clean": lift,
                },
            )
        )

    # UDI-only inflation
    udi_supply = "UDI-DI"
    udi_master = "UDIDI"
    if udi_supply in supply.columns and udi_master in master.columns:
        s = supply.copy()
        m = master.copy()
        s["_udi"] = clean_key_series(s[udi_supply])
        m["_udi"] = clean_key_series(m[udi_master])
        # Do not dedupe master — duplicate UDIs across licenses cause row inflation.
        udi_merged = s.merge(m, on="_udi", how="inner")
        udi_ratio = len(udi_merged) / max(supply_n, 1)
        results.append(
            CheckResult(
                name="udi_only_inflation",
                status="FLAG" if udi_ratio > UDI_INFLATION_FLAG else "PASS",
                detail=f"UDI-only join rows: {len(udi_merged):,} ({udi_ratio:.2%} of supply)",
                metrics={"ratio": udi_ratio, "rows": len(udi_merged)},
            )
        )

    # 2-key inflation
    two_l = ["의료기기품목일련번호", "모델일련번호"]
    two_r = ["의료기기품목일련번호", "모델일련번호"]
    if all(c in supply.columns for c in two_l) and all(c in master.columns for c in two_r):
        matched2, _, ratio2 = _merge_count(supply, master, two_l, two_r)
        results.append(
            CheckResult(
                name="two_key_inflation",
                status="FLAG" if ratio2 > TWO_KEY_INFLATION_FLAG else "PASS",
                detail=f"Item+model join rows: {matched2:,} ({ratio2:.2%} of supply)",
                metrics={"ratio": ratio2, "rows": matched2},
            )
        )

    return results
