"""Workbook and sheet discovery."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

from scripts.onsite.constants import (
    MASTER_SIGNATURE,
    OVERVIEW_SHEET_HINTS,
    SUPPLY_SIGNATURE,
    SUPPLY_SHEET_HINTS,
)
from scripts.onsite.loaders import list_sheets, probe_sheet_shape, read_sheet


@dataclass
class SheetInfo:
    name: str
    nrows: int
    ncols: int
    is_overview: bool
    is_supply_candidate: bool


@dataclass
class WorkbookInfo:
    path: Path
    role: str  # master | supply | unknown
    sheets: list[SheetInfo] = field(default_factory=list)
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


def _sheet_flags(name: str, columns: set[str]) -> tuple[bool, bool]:
    is_overview = any(h in name for h in OVERVIEW_SHEET_HINTS)
    is_supply_candidate = any(h in name for h in SUPPLY_SHEET_HINTS) or (
        "공급일자" in columns and "공급수량" in columns
    )
    return is_overview, is_supply_candidate


def discover_workbook(path: Path) -> WorkbookInfo:
    sheet_names = list_sheets(path)
    sheets: list[SheetInfo] = []
    role_votes: dict[str, int] = {"master": 0, "supply": 0, "unknown": 0}

    for sheet_name in sheet_names:
        nrows, ncols = probe_sheet_shape(path, sheet_name)
        header_df = read_sheet(path, sheet_name, nrows=1)
        columns = set(header_df.columns.astype(str))
        is_overview, is_supply_candidate = _sheet_flags(sheet_name, columns)
        sheets.append(
            SheetInfo(
                name=sheet_name,
                nrows=nrows,
                ncols=ncols,
                is_overview=is_overview,
                is_supply_candidate=is_supply_candidate,
            )
        )
        if not is_overview and nrows > 0:
            role_votes[_classify_role(columns)] += 1

    role = max(role_votes, key=lambda k: role_votes[k])
    if role_votes[role] == 0:
        role = "unknown"

    info = WorkbookInfo(path=path, role=role, sheets=sheets)

    supply_candidates = [
        s for s in sheets if s.is_supply_candidate and not s.is_overview and s.nrows > 0
    ]
    if supply_candidates:
        info.supply_sheet = max(supply_candidates, key=lambda s: s.nrows).name

    master_candidates = [
        s
        for s in sheets
        if not s.is_overview and s.nrows > 0 and not s.is_supply_candidate
    ]
    if role == "master" and master_candidates:
        info.master_sheet = max(master_candidates, key=lambda s: s.nrows).name
    elif role == "master" and sheets:
        non_overview = [s for s in sheets if not s.is_overview and s.nrows > 0]
        if non_overview:
            info.master_sheet = non_overview[0].name

    return info


def discover_data_dir(data_dir: Path) -> list[WorkbookInfo]:
    paths = sorted(data_dir.glob("*.xlsx"))
    return [discover_workbook(p) for p in paths]


def aggregate_inventory(workbooks: list[WorkbookInfo]) -> dict:
    masters = [w for w in workbooks if w.role == "master"]
    supplies = [w for w in workbooks if w.role == "supply"]
    return {
        "file_count": len(workbooks),
        "master_files": len(masters),
        "supply_files": len(supplies),
        "total_supply_rows": sum(
            s.nrows
            for w in supplies
            for s in w.sheets
            if w.supply_sheet and s.name == w.supply_sheet
        ),
        "workbooks": workbooks,
    }


def infer_tier(total_supply_rows: int) -> str:
    if total_supply_rows <= 20_000:
        return "sample"
    if total_supply_rows <= 2_000_000:
        return "top7_like"
    return "large"
