"""Join-key normalization."""

from __future__ import annotations

import pandas as pd

from scripts.onsite.schema import CheckResult


def clean_key_series(series: pd.Series) -> pd.Series:
    """Strip whitespace and trailing '.0' from Excel float-string keys."""
    return (
        series.astype("string")
        .str.strip()
        .str.replace(r"\.0$", "", regex=True)
        .replace({"<NA>": pd.NA, "nan": pd.NA, "None": pd.NA})
    )


def normalize_key_numeric(series: pd.Series) -> pd.Series:
    """Canonical integer string where values are numeric (handles 01000 vs 1000)."""
    cleaned = clean_key_series(series)
    numeric = pd.to_numeric(cleaned, errors="coerce")
    out = cleaned.copy()
    whole = numeric.notna() & (numeric % 1 == 0)
    out.loc[whole] = numeric.loc[whole].astype("int64").astype(str)
    return out


def apply_key_clean(df: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    """Return a copy with cleaned key columns."""
    out = df.copy()
    for col in columns:
        if col in out.columns:
            out[col] = clean_key_series(out[col])
    return out


def apply_key_clean_numeric(df: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    """Return a copy with numeric-normalized key columns."""
    out = df.copy()
    for col in columns:
        if col in out.columns:
            out[col] = normalize_key_numeric(out[col])
    return out


def composite_key_frame(df: pd.DataFrame, key_cols: tuple[str, ...]) -> pd.DataFrame:
    """Build a frame of cleaned composite keys."""
    missing = [c for c in key_cols if c not in df.columns]
    if missing:
        raise KeyError(f"Missing join columns: {missing}")
    cleaned = apply_key_clean(df, list(key_cols))
    return cleaned[list(key_cols)].dropna(how="any")


def detect_leading_zero_artifacts(df: pd.DataFrame, key_cols: list[str]) -> CheckResult:
    """Detect key values stored with leading zeros (text IDs)."""
    affected: list[str] = []
    for col in key_cols:
        if col not in df.columns:
            continue
        sample = df[col].dropna().astype(str).str.strip().head(5000)
        if sample.str.match(r"^0+[1-9]\d*$").any():
            affected.append(col)
    if affected:
        return CheckResult(
            name="leading_zero_keys",
            status="FLAG",
            detail=f"Leading-zero key values detected: {affected}",
            metrics={"columns": affected},
        )
    return CheckResult(
        name="leading_zero_keys",
        status="PASS",
        detail="No leading-zero key artifacts detected in sample",
    )
