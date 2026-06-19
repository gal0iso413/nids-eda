"""Excel loading with calamine fallback."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Protocol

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
    """Return (nrows, ncols) for a sheet whose first row is the column header."""
    engine = _excel_engine()
    header = pd.read_excel(path, sheet_name=sheet_name, engine=engine, nrows=0)
    ncols = len(header.columns)
    df = pd.read_excel(path, sheet_name=sheet_name, engine=engine, usecols=[0])
    return len(df), ncols


def probe_data_rows(path: Path, sheet_name: str) -> int:
    """Row count for a continuation sheet (no header row)."""
    engine = _excel_engine()
    df = pd.read_excel(
        path, sheet_name=sheet_name, engine=engine, header=None, usecols=[0]
    )
    return len(df)


def read_sheet(
    path: Path,
    sheet_name: str,
    *,
    usecols: list[str] | None = None,
    nrows: int | None = None,
    header: int | None = 0,
    names: list[str] | None = None,
) -> pd.DataFrame:
    engine = _excel_engine()
    kwargs: dict[str, Any] = {"sheet_name": sheet_name, "engine": engine}
    if usecols is not None:
        kwargs["usecols"] = usecols
    if nrows is not None:
        kwargs["nrows"] = nrows
    if header is not None:
        kwargs["header"] = header
    if names is not None:
        kwargs["names"] = names
    return pd.read_excel(path, **kwargs)


def _pick_profile_columns(
    all_columns: list[str], columns: list[str]
) -> list[str]:
    available = [c for c in columns if c in all_columns]
    if not available or len(available) < len(columns) // 2:
        return all_columns
    return available


def read_columns_if_large(
    path: Path,
    sheet_name: str,
    columns: list[str],
    estimated_rows: int,
) -> pd.DataFrame:
    """Read role-relevant columns from a single self-contained sheet."""
    engine = _excel_engine()
    header = pd.read_excel(path, sheet_name=sheet_name, engine=engine, nrows=0)
    all_columns = [str(c) for c in header.columns]
    usecols = _pick_profile_columns(all_columns, columns)

    if estimated_rows <= CHUNK_THRESHOLD_ROWS:
        return pd.read_excel(
            path, sheet_name=sheet_name, engine=engine, usecols=usecols
        )

    return pd.read_excel(path, sheet_name=sheet_name, engine=engine, usecols=usecols)


class _SheetRef(Protocol):
    name: str
    nrows: int
    has_header: bool


def read_workbook_columns(
    path: Path,
    sheets: list[_SheetRef],
    columns: list[str],
) -> pd.DataFrame:
    """Load all data sheets from one workbook.

  Sheet 1 is read with a header row. Later sheets are continuations with the
  same column layout and no repeated header (common NIDS row-limit splits).
    """
    engine = _excel_engine()
    frames: list[pd.DataFrame] = []
    all_columns: list[str] | None = None
    use_columns: list[str] | None = None

    for sheet in sheets:
        if sheet.nrows <= 0:
            continue

        if sheet.has_header:
            header = pd.read_excel(
                path, sheet_name=sheet.name, engine=engine, nrows=0
            )
            all_columns = [str(c) for c in header.columns]
            use_columns = _pick_profile_columns(all_columns, columns)
            frames.append(
                pd.read_excel(
                    path,
                    sheet_name=sheet.name,
                    engine=engine,
                    usecols=use_columns,
                )
            )
        else:
            if all_columns is None or use_columns is None:
                raise ValueError(
                    f"Continuation sheet {sheet.name!r} in {path.name} "
                    "has no preceding header sheet"
                )
            df = pd.read_excel(
                path,
                sheet_name=sheet.name,
                engine=engine,
                header=None,
                names=all_columns,
            )
            if use_columns != all_columns:
                df = df[use_columns]
            frames.append(df)

    if not frames:
        return pd.DataFrame()
    if len(frames) == 1:
        return frames[0]
    return pd.concat(frames, ignore_index=True)
