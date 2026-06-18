#!/usr/bin/env python3
"""NIDS on-site validation CLI — universal profiling for classes 1–3."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

# Allow running as script from repo root or kit folder
_REPO_ROOT = Path(__file__).resolve().parents[1]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from scripts.onsite.runner import print_summary, run_validation, smoke_test  # noqa: E402


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="NIDS on-site Excel validation (discovery, schema, join, class checks)"
    )
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=Path("data"),
        help="Folder containing Excel workbooks",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("reports"),
        help="Output folder for reports and figures",
    )
    parser.add_argument(
        "--tier",
        choices=["auto", "sample", "top7_like", "large"],
        default="auto",
        help="Data tier hint (auto-inferred from row counts)",
    )
    parser.add_argument(
        "--phase",
        type=str,
        default="discover,schema,join,class,report",
        help="Comma-separated phases: discover,schema,join,class,report",
    )
    parser.add_argument(
        "--max-minutes",
        type=float,
        default=110,
        help="Soft time budget in minutes",
    )
    parser.add_argument(
        "--smoke",
        action="store_true",
        help="Run environment smoke test only",
    )
    parser.add_argument(
        "--skip-figures",
        action="store_true",
        help="Skip PNG figure generation (faster on constrained machines)",
    )
    parser.add_argument(
        "--quiet",
        action="store_true",
        help="Suppress per-check progress lines (summary and log file still written)",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Extra progress detail (loads, phase starts)",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    output_dir = args.output.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    if args.smoke:
        results = smoke_test(output_dir)
        print_summary(results)
        return 0 if all(r.status != "FAIL" for r in results) else 1

    data_dir = args.data_dir.resolve()
    if not data_dir.is_dir():
        print(f"ERROR: data directory not found: {data_dir}")
        return 1

    phases = {p.strip() for p in args.phase.split(",") if p.strip()}
    result = run_validation(
        data_dir,
        output_dir,
        phases=phases,
        tier_override=args.tier,
        max_minutes=args.max_minutes,
        skip_figures=args.skip_figures,
        quiet=args.quiet,
        verbose=args.verbose,
    )
    print_summary(result["checks"])
    print(f"\nReports written to: {output_dir}")
    fails = sum(1 for c in result["checks"] if c.status == "FAIL")
    return 1 if fails > 0 else 0


if __name__ == "__main__":
    raise SystemExit(main())
