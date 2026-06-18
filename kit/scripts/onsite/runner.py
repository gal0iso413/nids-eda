"""Orchestrate on-site validation phases."""

from __future__ import annotations

import time
from pathlib import Path

import pandas as pd

from scripts.onsite.class_checks import (
    check_class1_anomaly,
    check_class2_forecast,
    check_class3_impact,
    check_class3_master_fields,
    check_price_sanity,
)
from scripts.onsite.constants import (
    MASTER_FIXTURE_ROW_CAP,
    MASTER_JOIN_KEYS,
    MASTER_PROFILE_COLUMNS,
    SUPPLY_JOIN_KEYS,
    SUPPLY_PROFILE_COLUMNS,
)
from scripts.onsite.discovery import (
    WorkbookInfo,
    aggregate_inventory,
    discover_data_dir,
    infer_tier,
)
from scripts.onsite.figures import generate_figures
from scripts.onsite.joins import run_join_checks
from scripts.onsite.keys import apply_key_clean, detect_leading_zero_artifacts
from scripts.onsite.loaders import read_columns_if_large
from scripts.onsite.progress import ProgressLogger
from scripts.onsite.report import (
    write_executive_summary,
    write_exports_json,
    write_json_summary,
    write_markdown_report,
)
from scripts.onsite.schema import (
    CheckResult,
    check_join_keys_present,
    detect_float_suffix_keys,
    profile_key_columns,
)


def smoke_test(output_dir: Path) -> list[CheckResult]:
    results: list[CheckResult] = []
    try:
        import pandas as pd  # noqa: F401
        results.append(CheckResult("smoke_pandas", "PASS", "pandas import OK"))
    except ImportError as e:
        results.append(CheckResult("smoke_pandas", "FAIL", str(e)))

    try:
        import python_calamine  # noqa: F401

        results.append(CheckResult("smoke_calamine", "PASS", "python-calamine import OK"))
    except ImportError:
        results.append(
            CheckResult(
                "smoke_calamine",
                "FLAG",
                "python-calamine not installed; using openpyxl (slower)",
            )
        )

    output_dir.mkdir(parents=True, exist_ok=True)
    test_file = output_dir / "_smoke_write.txt"
    test_file.write_text("ok", encoding="utf-8")
    test_file.unlink()
    results.append(CheckResult("smoke_write", "PASS", f"Write OK: {output_dir}"))
    return results


def _load_master(wb: WorkbookInfo, log: ProgressLogger | None = None) -> pd.DataFrame:
    cols = list(MASTER_PROFILE_COLUMNS)
    frames = []
    for s in wb.sheets:
        if s.is_overview or s.nrows <= 0 or s.is_supply_candidate:
            continue
        if log:
            log.load(f"{wb.path.name} / {s.name} — {s.nrows:,} rows")
        frames.append(read_columns_if_large(wb.path, s.name, cols, s.nrows))
    if not frames:
        sheet = wb.master_sheet or wb.sheets[0].name
        nrows = next(x.nrows for x in wb.sheets if x.name == sheet)
        if log:
            log.load(f"{wb.path.name} / {sheet} — {nrows:,} rows (fallback)")
        return read_columns_if_large(wb.path, sheet, cols, nrows)
    if len(frames) == 1:
        return frames[0]
    return pd.concat(frames, ignore_index=True)


def _load_supply(wb: WorkbookInfo, log: ProgressLogger | None = None) -> pd.DataFrame:
    cols = list(SUPPLY_PROFILE_COLUMNS)
    frames = []
    for s in wb.sheets:
        if s.is_overview or s.nrows <= 0 or not s.is_supply_candidate:
            continue
        if log:
            log.load(f"{wb.path.name} / {s.name} — {s.nrows:,} rows")
        frames.append(read_columns_if_large(wb.path, s.name, cols, s.nrows))
    if not frames:
        if not wb.supply_sheet:
            raise ValueError(f"No supply sheet in {wb.path}")
        nrows = next(x.nrows for x in wb.sheets if x.name == wb.supply_sheet)
        if log:
            log.load(f"{wb.path.name} / {wb.supply_sheet} — {nrows:,} rows")
        return read_columns_if_large(wb.path, wb.supply_sheet, cols, nrows)
    if len(frames) == 1:
        return frames[0]
    return pd.concat(frames, ignore_index=True)

def _concat_supply(
    workbooks: list[WorkbookInfo], log: ProgressLogger | None = None
) -> pd.DataFrame:
    frames = []
    for wb in workbooks:
        if wb.role == "supply" and wb.supply_sheet:
            frames.append(_load_supply(wb, log))
    if not frames:
        return pd.DataFrame()
    return pd.concat(frames, ignore_index=True)


def _concat_master(
    workbooks: list[WorkbookInfo], log: ProgressLogger | None = None
) -> tuple[pd.DataFrame, list[CheckResult]]:
    """Load and unify all master workbooks; dedupe on 3-key composite."""
    checks: list[CheckResult] = []
    frames: list[pd.DataFrame] = []
    per_file: dict[str, int] = {}

    for wb in workbooks:
        if wb.role == "master" and (wb.master_sheet or wb.sheets):
            df = _load_master(wb, log)
            per_file[wb.path.name] = len(df)
            frames.append(df)

    if not frames:
        return pd.DataFrame(), checks

    combined = pd.concat(frames, ignore_index=True)
    before = len(combined)
    key_clean = apply_key_clean(combined, list(MASTER_JOIN_KEYS))
    dup_mask = key_clean.duplicated(subset=list(MASTER_JOIN_KEYS), keep=False)
    n_dup_keys = int(dup_mask.sum())
    dedupe_idx = ~key_clean.duplicated(subset=list(MASTER_JOIN_KEYS), keep="first")
    master_df = combined.loc[dedupe_idx].reset_index(drop=True)
    after = len(master_df)

    if len(per_file) > 1:
        row_counts = list(per_file.values())
        min_rows = min(row_counts)
        max_rows = max(row_counts)
        status = "PASS"
        detail = (
            f"Concatenated {len(per_file)} master file(s): {per_file}; "
            f"{before:,} rows -> {after:,} after 3-key dedupe"
        )
        if min_rows < MASTER_FIXTURE_ROW_CAP and max_rows > MASTER_FIXTURE_ROW_CAP:
            status = "FAIL"
            detail += (
                "; suspected fixture master mixed with full extract "
                f"(min={min_rows}, max={max_rows})"
            )
        elif len(per_file) > 1:
            status = "FLAG"
        checks.append(
            CheckResult(
                name="multiple_masters",
                status=status,
                detail=detail,
                metrics={
                    "files": per_file,
                    "rows_before_dedupe": before,
                    "rows_after_dedupe": after,
                    "duplicate_key_rows": n_dup_keys,
                },
            )
        )

    return master_df, checks


def _workbook_inventory_lines(workbooks: list[WorkbookInfo]) -> list[str]:
    lines = []
    for wb in workbooks:
        lines.append(f"### {wb.path.name} ({wb.role})")
        for s in wb.sheets:
            tag = []
            if s.is_overview:
                tag.append("overview")
            if wb.supply_sheet == s.name:
                tag.append("supply_data")
            if wb.master_sheet == s.name:
                tag.append("master_data")
            lines.append(
                f"* Sheet `{s.name}`: {s.nrows:,} rows × {s.ncols} cols"
                + (f" [{', '.join(tag)}]" if tag else "")
            )
        lines.append("")
    return lines


def _append_check(
    checks: list[CheckResult],
    result: CheckResult,
    log: ProgressLogger | None,
    t0: float,
) -> None:
    checks.append(result)
    if log:
        log.check(result, time.time() - t0)


def _run_schema_checks(
    master_df: pd.DataFrame,
    supply_df: pd.DataFrame,
    master_wbs: list[WorkbookInfo],
    supply_wbs: list[WorkbookInfo],
    null_profiles: dict,
    checks: list[CheckResult],
    log: ProgressLogger | None,
) -> None:
    if not master_df.empty:
        null_profiles["master"] = profile_key_columns(master_df, "master")
        t0 = time.time()
        _append_check(checks, check_join_keys_present(master_df, "master"), log, t0)
        t0 = time.time()
        _append_check(
            checks,
            detect_float_suffix_keys(master_df, list(MASTER_JOIN_KEYS)),
            log,
            t0,
        )
        t0 = time.time()
        _append_check(
            checks,
            detect_leading_zero_artifacts(master_df, list(MASTER_JOIN_KEYS)),
            log,
            t0,
        )
        master_ncols = max(
            (
                s.ncols
                for w in master_wbs
                for s in w.sheets
                if (w.master_sheet and s.name == w.master_sheet)
                or (not w.master_sheet and s.nrows > 0 and not s.is_overview)
            ),
            default=len(master_df.columns),
        )
        t0 = time.time()
        _append_check(
            checks,
            CheckResult(
                name="master_column_count",
                status="PASS"
                if master_ncols == 93
                else ("FLAG" if abs(master_ncols - 93) <= 5 else "FAIL"),
                detail=f"Observed {master_ncols} columns (reference: master=93, supply=71)",
                metrics={"ncols": master_ncols, "expected_reference": 93},
            ),
            log,
            t0,
        )
    else:
        _append_check(
            checks,
            CheckResult("master_missing", "FAIL", "No master workbook classified"),
            log,
            time.time(),
        )

    if not supply_df.empty:
        null_profiles["supply"] = profile_key_columns(supply_df, "supply")
        t0 = time.time()
        _append_check(checks, check_join_keys_present(supply_df, "supply"), log, t0)
        t0 = time.time()
        _append_check(
            checks,
            detect_float_suffix_keys(supply_df, list(SUPPLY_JOIN_KEYS)),
            log,
            t0,
        )
        t0 = time.time()
        _append_check(
            checks,
            detect_leading_zero_artifacts(supply_df, list(SUPPLY_JOIN_KEYS)),
            log,
            t0,
        )
        supply_ncols = max(
            (
                s.ncols
                for w in supply_wbs
                for s in w.sheets
                if w.supply_sheet and s.name == w.supply_sheet
            ),
            default=len(supply_df.columns),
        )
        t0 = time.time()
        _append_check(
            checks,
            CheckResult(
                name="supply_column_count",
                status="PASS"
                if supply_ncols == 71
                else ("FLAG" if abs(supply_ncols - 71) <= 5 else "FAIL"),
                detail=f"Observed {supply_ncols} columns (reference: master=93, supply=71)",
                metrics={"ncols": supply_ncols, "expected_reference": 71},
            ),
            log,
            t0,
        )
        for r in check_price_sanity(supply_df):
            t0 = time.time()
            _append_check(checks, r, log, t0)
    else:
        _append_check(
            checks,
            CheckResult("supply_missing", "FAIL", "No supply workbook classified"),
            log,
            time.time(),
        )


def run_validation(
    data_dir: Path,
    output_dir: Path,
    *,
    phases: set[str] | None = None,
    tier_override: str = "auto",
    max_minutes: float = 110,
    skip_figures: bool = False,
    quiet: bool = False,
    verbose: bool = False,
) -> dict:
    start = time.time()
    phases = phases or {"discover", "schema", "join", "class", "report"}
    all_phases = phases | {"report"}
    log = ProgressLogger(output_dir, quiet=quiet, verbose=verbose)
    log.start(data_dir)

    checks: list[CheckResult] = []
    null_profiles: dict = {}

    log.phase_begin("discover")
    workbooks = discover_data_dir(data_dir)
    inventory = aggregate_inventory(workbooks)
    tier = tier_override if tier_override != "auto" else infer_tier(inventory["total_supply_rows"])

    if not workbooks:
        r = CheckResult("discovery", "FAIL", f"No .xlsx files in {data_dir}")
        _append_check(checks, r, log, time.time())
        write_json_summary(output_dir, checks)
        log.finish(checks, output_dir)
        return {"checks": checks, "inventory": inventory, "tier": tier}

    r = CheckResult(
        "discovery",
        "PASS",
        f"Found {len(workbooks)} workbook(s); tier={tier}",
        metrics={"tier": tier, **{k: v for k, v in inventory.items() if k != "workbooks"}},
    )
    _append_check(checks, r, log, time.time())
    log.phase_done("discover", f"{len(workbooks)} workbook(s), tier={tier}")

    master_wbs = [w for w in workbooks if w.role == "master"]
    supply_wbs = [w for w in workbooks if w.role == "supply"]

    master_df = pd.DataFrame()
    if master_wbs and ("schema" in all_phases or "join" in all_phases or "class" in all_phases):
        log.phase_begin("load_master")
        master_df, master_checks = _concat_master(master_wbs, log)
        for mc in master_checks:
            _append_check(checks, mc, log, time.time())
        log.phase_done("load_master", f"{len(master_df):,} unified rows")

    supply_df = pd.DataFrame()
    if "schema" in all_phases or "join" in all_phases or "class" in all_phases:
        if supply_wbs:
            log.phase_begin("load_supply")
            supply_df = _concat_supply(supply_wbs, log)
            log.phase_done("load_supply", f"{len(supply_df):,} unified rows")

    if time.time() - start > max_minutes * 60:
        _append_check(
            checks,
            CheckResult("time_budget", "FLAG", "Time budget exceeded before schema"),
            log,
            time.time(),
        )
        log.finish(checks, output_dir)
        return {"checks": checks, "inventory": inventory, "tier": tier}

    if "schema" in all_phases:
        log.phase_begin("schema")
        _run_schema_checks(
            master_df, supply_df, master_wbs, supply_wbs, null_profiles, checks, log
        )
        log.phase_done("schema")

    if "join" in all_phases and not master_df.empty and not supply_df.empty:
        log.phase_begin("join")
        for r in run_join_checks(supply_df, master_df):
            t0 = time.time()
            _append_check(checks, r, log, t0)
        log.phase_done("join")

    if "class" in all_phases and not supply_df.empty:
        log.phase_begin("class1")
        if not master_df.empty:
            for r in check_class1_anomaly(supply_df, master_df):
                t0 = time.time()
                _append_check(checks, r, log, t0)
        log.phase_done("class1")

        log.phase_begin("class3")
        for r in check_class3_impact(supply_df):
            t0 = time.time()
            _append_check(checks, r, log, t0)
        if not master_df.empty:
            for r in check_class3_master_fields(master_df):
                t0 = time.time()
                _append_check(checks, r, log, t0)
        log.phase_done("class3")

        log.phase_begin("class2")
        for r in check_class2_forecast(supply_df, master_df if not master_df.empty else None):
            t0 = time.time()
            _append_check(checks, r, log, t0)
        log.phase_done("class2")

    if "report" in all_phases:
        log.phase_begin("report")
        wb_lines = _workbook_inventory_lines(workbooks)
        write_markdown_report(
            output_dir,
            checks=checks,
            inventory=inventory,
            null_profiles=null_profiles,
            workbook_lines=wb_lines,
            tier=tier,
        )
        write_json_summary(output_dir, checks, inventory=inventory, tier=tier)
        write_exports_json(output_dir, checks, inventory, tier)
        write_executive_summary(output_dir, checks, inventory, tier)
        if not supply_df.empty and not skip_figures:
            generate_figures(
                output_dir / "figures",
                checks,
                null_profiles,
                supply_df,
            )
        log.phase_done("report")

    elapsed = time.time() - start
    _append_check(
        checks,
        CheckResult(
            "runtime",
            "PASS",
            f"Completed in {elapsed / 60:.1f} minutes",
            metrics={"elapsed_seconds": elapsed},
        ),
        log,
        time.time(),
    )
    log.finish(checks, output_dir)
    return {
        "checks": checks,
        "inventory": inventory,
        "tier": tier,
        "elapsed_seconds": elapsed,
    }


def print_summary(checks: list[CheckResult]) -> None:
    counts = {"PASS": 0, "FLAG": 0, "FAIL": 0}
    for c in checks:
        counts[c.status] = counts.get(c.status, 0) + 1
    print("\n=== NIDS On-Site Validation Summary ===")
    print(f"PASS: {counts['PASS']} | FLAG: {counts['FLAG']} | FAIL: {counts['FAIL']}")
    print("\nTop blockers:")
    blockers = [c for c in checks if c.status in ("FAIL", "FLAG")]
    for c in blockers[:5]:
        print(f"  [{c.status}] {c.name}: {c.detail}")
    if not blockers:
        print("  (none)")
