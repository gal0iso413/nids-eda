"""Schema profiling and dictionary alignment."""

from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd

from scripts.onsite.constants import (
    MASTER_JOIN_KEYS,
    MASTER_PROFILE_COLUMNS,
    NULL_FLAG_EXTREME,
    NULL_FLAG_MODERATE,
    SUPPLY_JOIN_KEYS,
    SUPPLY_PROFILE_COLUMNS,
)


@dataclass
class CheckResult:
    name: str
    status: str  # PASS | FLAG | FAIL
    detail: str
    metrics: dict = field(default_factory=dict)


def profile_nulls(df: pd.DataFrame) -> list[dict]:
    rows = []
    n = len(df)
    if n == 0:
        return rows
    for col in df.columns:
        null_count = int(df[col].isna().sum())
        null_rate = null_count / n
        entry = {
            "column": str(col),
            "null_count": null_count,
            "null_rate": round(null_rate, 4),
            "cardinality": int(df[col].nunique(dropna=True)),
        }
        if null_rate > NULL_FLAG_EXTREME:
            entry["flag"] = "extreme_null"
        elif null_rate > NULL_FLAG_MODERATE:
            entry["flag"] = "moderate_null"
        rows.append(entry)
    return rows


def profile_key_columns(df: pd.DataFrame, role: str) -> list[dict]:
    profile_set = MASTER_PROFILE_COLUMNS if role == "master" else SUPPLY_PROFILE_COLUMNS
    cols = [c for c in df.columns if str(c) in profile_set]
    if not cols:
        return profile_nulls(df)
    return profile_nulls(df[cols])


def check_join_keys_present(df: pd.DataFrame, role: str) -> CheckResult:
    required = list(MASTER_JOIN_KEYS if role == "master" else SUPPLY_JOIN_KEYS)
    missing = [c for c in required if c not in df.columns]
    if missing:
        return CheckResult(
            name=f"{role}_join_keys",
            status="FAIL",
            detail=f"Missing join keys: {missing}",
            metrics={"missing": missing},
        )
    return CheckResult(
        name=f"{role}_join_keys",
        status="PASS",
        detail="All composite join keys present",
        metrics={"keys": required},
    )


def detect_float_suffix_keys(df: pd.DataFrame, key_cols: list[str]) -> CheckResult:
    affected = []
    for col in key_cols:
        if col not in df.columns:
            continue
        sample = df[col].dropna().astype(str).head(5000)
        if sample.str.endswith(".0").any():
            affected.append(col)
    if affected:
        return CheckResult(
            name="float_suffix_keys",
            status="FLAG",
            detail=f"Trailing '.0' detected in keys (auto-clean applied): {affected}",
            metrics={"columns": affected},
        )
    return CheckResult(
        name="float_suffix_keys",
        status="PASS",
        detail="No float-suffix key artifacts detected in sample",
    )


def unexpected_columns(df: pd.DataFrame, expected_count: int, role: str) -> CheckResult:
    ncols = len(df.columns)
    delta = ncols - expected_count
    status = "PASS"
    if role == "master" and ncols != 93:
        status = "FLAG" if abs(delta) <= 5 else "FAIL"
    elif role == "supply" and ncols != 71:
        status = "FLAG" if abs(delta) <= 5 else "FAIL"
    return CheckResult(
        name=f"{role}_column_count",
        status=status,
        detail=f"Observed {ncols} columns (reference: master=93, supply=71)",
        metrics={"ncols": ncols, "expected_reference": 93 if role == "master" else 71},
    )
