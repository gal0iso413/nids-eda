"""Excel loading with calamine fallback."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd

from scripts.onsite.constants import CHUNK_THRESHOLD_ROWS


def _excel_engine() -> str:
    try:
        import python_calamine  # noqa: F401

        return "calamine"
    except ImportError:
        return "openpyxl"


def list_sheets(path: Path) -> list[str]:
    engine = _excel_engine()
    xl = pd.ExcelFile(path, engine=engine)
    return list(xl.sheet_names)


def probe_sheet_shape(path: Path, sheet_name: str) -> tuple[int, int]:
    """Return (nrows, ncols) — header + first column only (fast, reliable on NIDS exports)."""
    engine = _excel_engine()
    header = pd.read_excel(path, sheet_name=sheet_name, engine=engine, nrows=0)
    ncols = len(header.columns)
    df = pd.read_excel(path, sheet_name=sheet_name, engine=engine, usecols=[0])
    return len(df), ncols


def read_sheet(
    path: Path,
    sheet_name: str,
    *,
    usecols: list[str] | None = None,
    nrows: int | None = None,
) -> pd.DataFrame:
    engine = _excel_engine()
    kwargs: dict[str, Any] = {"sheet_name": sheet_name, "engine": engine}
    if usecols is not None:
        kwargs["usecols"] = usecols
    if nrows is not None:
        kwargs["nrows"] = nrows
    return pd.read_excel(path, **kwargs)


def read_columns_if_large(
    path: Path,
    sheet_name: str,
    columns: list[str],
    estimated_rows: int,
) -> pd.DataFrame:
    """Read role-relevant columns; fall back to full sheet when subset is unavailable."""
    engine = _excel_engine()
    header = pd.read_excel(path, sheet_name=sheet_name, engine=engine, nrows=0)
    available = [c for c in columns if c in header.columns]

    if not available or len(available) < len(columns) // 2:
        return pd.read_excel(path, sheet_name=sheet_name, engine=engine)

    if estimated_rows <= CHUNK_THRESHOLD_ROWS:
        return pd.read_excel(
            path, sheet_name=sheet_name, engine=engine, usecols=available
        )

    return pd.read_excel(path, sheet_name=sheet_name, engine=engine, usecols=available)
