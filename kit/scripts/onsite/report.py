"""Markdown and JSON report generation."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from scripts.onsite.schema import CheckResult


def _count_status(checks: list[CheckResult]) -> dict[str, int]:
    counts = {"PASS": 0, "FLAG": 0, "FAIL": 0}
    for c in checks:
        counts[c.status] = counts.get(c.status, 0) + 1
    return counts


def executive_bullets(checks: list[CheckResult], inventory: dict) -> list[str]:
    bullets: list[str] = []
    bullets.append(
        f"Discovered {inventory.get('file_count', 0)} workbook(s): "
        f"{inventory.get('master_files', 0)} master, "
        f"{inventory.get('supply_files', 0)} supply; "
        f"~{inventory.get('total_supply_rows', 0):,} supply rows."
    )
    counts = _count_status(checks)
    bullets.append(
        f"Validation summary: {counts['PASS']} PASS, "
        f"{counts['FLAG']} FLAG, {counts['FAIL']} FAIL."
    )
    for c in checks:
        if c.status == "FAIL":
            bullets.append(f"FAIL: {c.name} — {c.detail}")
    for c in checks:
        if c.name == "composite_3key_join":
            bullets.append(c.detail)
            break
    flags = [c for c in checks if c.status == "FLAG"][:5]
    for c in flags:
        bullets.append(f"FLAG: {c.name} — {c.detail}")
    return bullets[:8]


def write_markdown_report(
    output_dir: Path,
    *,
    checks: list[CheckResult],
    inventory: dict,
    null_profiles: dict,
    workbook_lines: list[str],
    tier: str,
) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    today = date.today().isoformat()
    path = output_dir / f"onsite_report_{today}.md"

    bullets = executive_bullets(checks, inventory)
    lines = [
        f"# Data Profile — NIDS On-Site Validation",
        "",
        f"> **Agent:** universal (classes 1–3)  ",
        f"> **Date:** {today}  ",
        f"> **Tier:** {tier}  ",
        f"> **Workbooks profiled:** see inventory below",
        "",
        "## 1. Executive summary",
        "",
    ]
    for b in bullets:
        lines.append(f"* {b}")
    lines.extend(["", "## 2. Workbook inventory", ""])
    lines.extend(workbook_lines)
    lines.extend(["", "## 3. Column profile", ""])
    for role, profiles in null_profiles.items():
        lines.append(f"### {role}")
        flagged = [p for p in profiles if p.get("flag")]
        if not flagged:
            lines.append("* No columns above 20% null in key profile set.")
        else:
            lines.append("| Column | Null Rate | Cardinality | Flag |")
            lines.append("|--------|-----------|-------------|------|")
            for p in flagged[:30]:
                lines.append(
                    f"| {p['column']} | {p['null_rate']:.1%} | "
                    f"{p['cardinality']} | {p.get('flag', '')} |"
                )
        lines.append("")

    lines.extend(["## 4. Dictionary alignment", ""])
    dict_checks = [c for c in checks if "join_keys" in c.name or "column_count" in c.name]
    for c in dict_checks:
        lines.append(f"* **{c.name}** [{c.status}]: {c.detail}")
    lines.extend(["", "## 5. Join feasibility", ""])
    for c in checks:
        if "join" in c.name or "inflation" in c.name or c.name == "numeric_normalized_join":
            lines.append(f"* **{c.name}** [{c.status}]: {c.detail}")

    lines.extend(["", "## 6. Drift and quality flags", ""])
    for c in checks:
        if (
            c.name.startswith("price_")
            or c.name.startswith("float_")
            or c.name.startswith("leading_zero")
            or c.name == "numeric_normalized_join"
        ):
            lines.append(f"* **{c.name}** [{c.status}]: {c.detail}")

    lines.extend(["", "## 7. Class readiness (exportable aggregates)", ""])
    for label, prefix in (
        ("Class 1 — anomaly / graph", "class1_"),
        ("Class 3 — impact / MCDM", "class3_"),
        ("Class 2 — forecast / survival", "class2_"),
    ):
        class_checks = [c for c in checks if c.name.startswith(prefix)]
        if class_checks:
            lines.append(f"### {label}")
            for c in class_checks:
                lines.append(f"* **{c.name}** [{c.status}]: {c.detail}")
            lines.append("")

    lines.extend(["", "## 8. Recommended next steps", ""])
    if any(c.status == "FAIL" for c in checks):
        lines.append("* Resolve FAIL checks with NIDS before modeling.")
    lines.append("* Fill QUESTIONS.md with on-site stakeholder answers.")
    lines.append("* Photograph executive_summary.png for handoff if export blocked.")
    lines.append("* Re-profile after schema clarifications.")

    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def _checks_by_prefix(checks: list[CheckResult], prefix: str) -> dict[str, dict]:
    return {
        c.name: {"status": c.status, "detail": c.detail, "metrics": c.metrics}
        for c in checks
        if c.name.startswith(prefix)
    }


def _check_metrics(checks: list[CheckResult], name: str) -> dict:
    for c in checks:
        if c.name == name:
            return c.metrics
    return {}


def build_export_aggregates(
    checks: list[CheckResult],
    inventory: dict,
    tier: str,
) -> dict:
    """Structured offsite handoff block — metrics without raw row data."""
    join_block = {
        "composite_3key_join": _check_metrics(checks, "composite_3key_join"),
        "numeric_normalized_join": _check_metrics(checks, "numeric_normalized_join"),
        "udi_only_inflation": _check_metrics(checks, "udi_only_inflation"),
    }

    class1 = _checks_by_prefix(checks, "class1_")
    class2 = _checks_by_prefix(checks, "class2_")
    class3 = _checks_by_prefix(checks, "class3_")

    return {
        "meta": {
            "tier": tier,
            "file_count": inventory.get("file_count", 0),
            "master_files": inventory.get("master_files", 0),
            "supply_files": inventory.get("supply_files", 0),
            "total_supply_rows": inventory.get("total_supply_rows", 0),
        },
        "join": join_block,
        "class1": {
            "checks": class1,
            "hospital_pricing": _check_metrics(checks, "class1_hospital_pricing"),
            "supply_form_distribution": _check_metrics(checks, "class1_supply_form_distribution"),
            "supply_class_distribution": _check_metrics(checks, "class1_supply_class_distribution"),
            "path_feasibility": _check_metrics(checks, "class1_path_feasibility"),
            "trace_field_nulls": _check_metrics(checks, "class1_trace_field_nulls"),
            "hospital_price_null_by_month": _check_metrics(
                checks, "class1_hospital_price_null_by_month"
            ),
        },
        "class2": {
            "checks": class2,
            "date_coverage": {
                c.name.removeprefix("class2_date_coverage_"): c.metrics
                for c in checks
                if c.name.startswith("class2_date_coverage_")
            },
            "monthly_rows": _check_metrics(checks, "class2_monthly_row_counts").get(
                "monthly_rows", {}
            ),
            "monthly_amount_sums": _check_metrics(checks, "class2_monthly_amount_sums").get(
                "monthly_amount", {}
            ),
            "months_per_item_group": _check_metrics(checks, "class2_months_per_item_group").get(
                "months_per_group", {}
            ),
            "udi_month_gap_summary": _check_metrics(checks, "class2_udi_month_gap_summary"),
            "customer_diversity_per_udi_month": _check_metrics(
                checks, "class2_customer_diversity_per_udi_month"
            ),
            "master_lifecycle_null_rates": {
                c.name.removeprefix("class2_master_lifecycle_"): c.metrics
                for c in checks
                if c.name.startswith("class2_master_lifecycle_")
            },
        },
        "class3": {
            "checks": class3,
            "item_groups": {
                c.metrics.get("item_group", c.name.removeprefix("class3_item_group_")): {
                    "unique_models": c.metrics.get("unique_models"),
                    "unique_udi_di": c.metrics.get("unique_udi_di"),
                    "unique_hospitals": c.metrics.get("unique_hospitals"),
                    "hhi_amount": c.metrics.get("hhi_amount"),
                    "top3_share": c.metrics.get("top3_share"),
                }
                for c in checks
                if c.name.startswith("class3_item_group_")
            },
            "clinical_flag_null_rates": {
                c.name.removeprefix("class3_clinical_flag_"): c.metrics.get("null_rate")
                for c in checks
                if c.name.startswith("class3_clinical_flag_")
            },
            "master_field_null_rates": {
                c.name.removeprefix("class3_master_field_"): c.metrics
                for c in checks
                if c.name.startswith("class3_master_field_")
            },
        },
    }


def write_json_summary(
    output_dir: Path,
    checks: list[CheckResult],
    *,
    inventory: dict | None = None,
    tier: str = "",
) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    today = date.today().isoformat()
    path = output_dir / f"onsite_summary_{today}.json"
    payload: dict = {
        "date": today,
        "counts": _count_status(checks),
        "checks": [
            {"name": c.name, "status": c.status, "detail": c.detail, "metrics": c.metrics}
            for c in checks
        ],
    }
    if inventory is not None:
        payload["exports"] = build_export_aggregates(checks, inventory, tier)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def write_exports_json(
    output_dir: Path,
    checks: list[CheckResult],
    inventory: dict,
    tier: str,
) -> Path:
    """Standalone export file for offsite modeling (no raw data)."""
    output_dir.mkdir(parents=True, exist_ok=True)
    today = date.today().isoformat()
    path = output_dir / f"onsite_exports_{today}.json"
    payload = {
        "date": today,
        "handoff_note": "Zip reports/ only — never export data/",
        "counts": _count_status(checks),
        "exports": build_export_aggregates(checks, inventory, tier),
    }
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def write_executive_summary(
    output_dir: Path,
    checks: list[CheckResult],
    inventory: dict,
    tier: str,
) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    today = date.today().isoformat()
    path = output_dir / f"executive_summary_{today}.md"
    counts = _count_status(checks)
    blockers = [c for c in checks if c.status in ("FAIL", "FLAG")][:7]

    lines = [
        "# NIDS On-Site — Executive Summary (1 page)",
        "",
        f"**Date:** {today} | **Tier:** {tier}",
        "",
        "## Data inventory",
        f"- Files: {inventory.get('file_count', 0)} | "
        f"Supply rows: ~{inventory.get('total_supply_rows', 0):,}",
        "",
        "## Validation counts",
        f"- PASS: {counts['PASS']} | FLAG: {counts['FLAG']} | FAIL: {counts['FAIL']}",
        "",
        "## Top findings",
    ]
    for c in blockers:
        lines.append(f"- [{c.status}] {c.name}: {c.detail}")
    if not blockers:
        lines.append("- All checks passed.")
    lines.extend(
        [
            "",
            "## Handoff",
            "- Full report: onsite_report_*.md",
            "- Machine-readable: onsite_summary_*.json",
            "- Offsite modeling: onsite_exports_*.json",
            "- Run log: run_log_*.txt",
            "- Figures: reports/figures/*.png",
            "- Questions: QUESTIONS_ANSWERED.md",
            "- Zip **reports/** only — never export data/",
        ]
    )
    path.write_text("\n".join(lines), encoding="utf-8")
    return path
