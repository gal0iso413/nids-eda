"""Workbook and sheet discovery."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from scripts.onsite.constants import (
    MASTER_SIGNATURE,
    OVERVIEW_SHEET_HINTS,
    SUPPLY_SIGNATURE,
    SUPPLY_SHEET_HINTS,
)
from scripts.onsite.loaders import (
    list_sheets,
    probe_data_rows,
    probe_sheet_shape,
    read_sheet,
)


@dataclass
class SheetInfo:
    name: str
    nrows: int
    ncols: int
    has_header: bool = True
    sheet_role: str | None = None  # flat layout only: master | supply


@dataclass
class WorkbookInfo:
    path: Path
    role: str  # master | supply | unknown
    sheets: list[SheetInfo] = field(default_factory=list)
    layout: str = "split"  # split | flat
    supply_sheet: str | None = None
    master_sheet: str | None = None


def _classify_role(columns: set[str]) -> str:
    master_score = len(columns & MASTER_SIGNATURE)
    supply_score = len(columns & SUPPLY_SIGNATURE)
    if master_score >= 2 and supply_score == 0:
        return "master"
    if supply_score >= 2:
        return "supply"
    if master_score > supply_score:
        return "master"
    if supply_score > master_score:
        return "supply"
    return "unknown"


def _is_overview_sheet(name: str) -> bool:
    return any(h in name for h in OVERVIEW_SHEET_HINTS)


def _is_supply_sheet(name: str, columns: set[str]) -> bool:
    return any(h in name for h in SUPPLY_SHEET_HINTS) or (
        "공급일자" in columns and "공급수량" in columns
    )


def discover_workbook_split(path: Path, role: str) -> WorkbookInfo:
    """Fast discovery: role from folder; sheet 1 has header, rest are continuations."""
    sheet_names = list_sheets(path)
    sheets: list[SheetInfo] = []
    ncols = 0

    for index, sheet_name in enumerate(sheet_names):
        has_header = index == 0
        if has_header:
            nrows, ncols = probe_sheet_shape(path, sheet_name)
        else:
            nrows = probe_data_rows(path, sheet_name)
        if nrows <= 0:
            continue
        sheets.append(
            SheetInfo(
                name=sheet_name,
                nrows=nrows,
                ncols=ncols,
                has_header=has_header,
            )
        )

    info = WorkbookInfo(path=path, role=role, sheets=sheets, layout="split")
    if sheets:
        primary = sheets[0].name
        if role == "master":
            info.master_sheet = primary
        elif role == "supply":
            info.supply_sheet = primary
    return info


def discover_workbook_flat(path: Path) -> WorkbookInfo:
    """Legacy flat data/ layout with column-based role and sheet sniffing."""
    sheet_names = list_sheets(path)
    sheets: list[SheetInfo] = []
    role_votes: dict[str, int] = {"master": 0, "supply": 0, "unknown": 0}

    for sheet_name in sheet_names:
        nrows, ncols = probe_sheet_shape(path, sheet_name)
        header_df = read_sheet(path, sheet_name, nrows=1)
        columns = set(header_df.columns.astype(str))
        is_overview = _is_overview_sheet(sheet_name)
        is_supply = _is_supply_sheet(sheet_name, columns)
        if is_overview or nrows <= 0:
            continue
        sheet_role = "supply" if is_supply else "master"
        sheets.append(
            SheetInfo(
                name=sheet_name,
                nrows=nrows,
                ncols=ncols,
                has_header=True,
                sheet_role=sheet_role,
            )
        )
        role_votes[_classify_role(columns)] += 1

    role = max(role_votes, key=lambda k: role_votes[k])
    if role_votes[role] == 0:
        role = "unknown"

    info = WorkbookInfo(path=path, role=role, sheets=sheets, layout="flat")
    if sheets:
        role_sheets = [s for s in sheets if s.sheet_role == role]
        primary_pool = role_sheets or sheets
        primary = max(primary_pool, key=lambda s: s.nrows).name
        if role == "supply":
            info.supply_sheet = primary
        elif role == "master":
            info.master_sheet = primary
    return info


def _uses_split_layout(data_dir: Path) -> bool:
    return (data_dir / "master").is_dir() or (data_dir / "supply").is_dir()


def discover_data_dir(data_dir: Path) -> list[WorkbookInfo]:
    if _uses_split_layout(data_dir):
        workbooks: list[WorkbookInfo] = []
        master_dir = data_dir / "master"
        supply_dir = data_dir / "supply"
        if master_dir.is_dir():
            workbooks.extend(
                discover_workbook_split(path, "master")
                for path in sorted(master_dir.glob("*.xlsx"))
            )
        if supply_dir.is_dir():
            workbooks.extend(
                discover_workbook_split(path, "supply")
                for path in sorted(supply_dir.glob("*.xlsx"))
            )
        return workbooks

    return [discover_workbook_flat(path) for path in sorted(data_dir.glob("*.xlsx"))]


def aggregate_inventory(workbooks: list[WorkbookInfo]) -> dict:
    masters = [w for w in workbooks if w.role == "master"]
    supplies = [w for w in workbooks if w.role == "supply"]
    return {
        "file_count": len(workbooks),
        "master_files": len(masters),
        "supply_files": len(supplies),
        "layout": workbooks[0].layout if workbooks else "flat",
        "total_supply_rows": sum(
            s.nrows for w in supplies for s in w.sheets if s.nrows > 0
        ),
        "total_master_rows": sum(
            s.nrows for w in masters for s in w.sheets if s.nrows > 0
        ),
        "workbooks": workbooks,
    }


def infer_tier(total_supply_rows: int) -> str:
    if total_supply_rows <= 20_000:
        return "sample"
    if total_supply_rows <= 2_000_000:
        return "top7_like"
    return "large"
