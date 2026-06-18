"""Optional PNG figures for no-export handoff."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from scripts.onsite.constants import PRICE_SANITY_MAX_KRW
from scripts.onsite.schema import CheckResult


def _try_import_matplotlib():
    try:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        return plt
    except ImportError:
        return None


def plot_check_summary(checks: list[CheckResult], output_path: Path) -> bool:
    plt = _try_import_matplotlib()
    if plt is None:
        return False

    counts = {"PASS": 0, "FLAG": 0, "FAIL": 0}
    for c in checks:
        counts[c.status] = counts.get(c.status, 0) + 1

    fig, ax = plt.subplots(figsize=(6, 4))
    labels = list(counts.keys())
    values = [counts[k] for k in labels]
    colors = {"PASS": "#2ecc71", "FLAG": "#f39c12", "FAIL": "#e74c3c"}
    ax.bar(labels, values, color=[colors.get(l, "#95a5a6") for l in labels])
    ax.set_title("On-Site Validation Summary")
    ax.set_ylabel("Check count")
    fig.tight_layout()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_path, dpi=120)
    plt.close(fig)
    return True


def plot_null_heatmap(null_profiles: dict, output_path: Path, top_n: int = 15) -> bool:
    plt = _try_import_matplotlib()
    if plt is None:
        return False

    rows = []
    for role, profiles in null_profiles.items():
        flagged = sorted(
            [p for p in profiles if p.get("flag")],
            key=lambda x: x["null_rate"],
            reverse=True,
        )[:top_n]
        for i, p in enumerate(flagged):
            rows.append((f"{role[0]}{i + 1}", p["null_rate"]))

    if not rows:
        return False

    labels, rates = zip(*rows)
    fig, ax = plt.subplots(figsize=(8, max(4, len(rows) * 0.35)))
    ax.barh(list(labels), list(rates), color="#3498db")
    ax.set_xlabel("Null rate")
    ax.set_title("Key Column Null Rates (flagged)")
    ax.set_xlim(0, 1)
    fig.tight_layout()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_path, dpi=120)
    plt.close(fig)
    return True


def plot_monthly_volume(supply: pd.DataFrame, output_path: Path) -> bool:
    plt = _try_import_matplotlib()
    if plt is None or "공급내역기준연월" not in supply.columns:
        return False

    monthly = (
        supply.groupby("공급내역기준연월").size().sort_index()
    )
    if len(monthly) == 0:
        return False

    fig, ax = plt.subplots(figsize=(8, 4))
    ax.plot(range(len(monthly)), monthly.values, marker="o", markersize=3)
    ax.set_title("Supply Row Count by Base Month")
    ax.set_xlabel("Month index (sorted)")
    ax.set_ylabel("Row count")
    fig.tight_layout()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_path, dpi=120)
    plt.close(fig)
    return True


def generate_figures(
    figures_dir: Path,
    checks: list[CheckResult],
    null_profiles: dict,
    supply: pd.DataFrame | None,
) -> list[Path]:
    created: list[Path] = []
    if plot_check_summary(checks, figures_dir / "validation_summary.png"):
        created.append(figures_dir / "validation_summary.png")
    if plot_null_heatmap(null_profiles, figures_dir / "null_rates.png"):
        created.append(figures_dir / "null_rates.png")
    if supply is not None and plot_monthly_volume(supply, figures_dir / "monthly_volume.png"):
        created.append(figures_dir / "monthly_volume.png")
    return created
