"""Class 1/2/3 spot checks."""

from __future__ import annotations

import pandas as pd

from scripts.onsite.constants import (
    CLASS1_PATH_COLUMNS,
    CLASS1_TRACE_COLUMNS,
    CLASS2_LIFECYCLE_COLUMNS,
    CLASS2_SILENCE_GAP_MONTHS,
    CLASS3_MASTER_COMMERCIAL_COLUMNS,
    DISCARD_SUPPLY_CLASS,
    HOSPITAL_SUPPLY_FORM,
    IMPORT_BUSINESS_TYPE,
    PRICE_SANITY_MAX_KRW,
)
from scripts.onsite.schema import CheckResult


def _null_rate(series: pd.Series) -> float:
    if len(series) == 0:
        return 0.0
    return float(series.isna().mean())


def _zero_rate(series: pd.Series) -> float:
    if len(series) == 0:
        return 0.0
    numeric = pd.to_numeric(series, errors="coerce")
    return float((numeric == 0).mean())


def check_price_sanity(supply: pd.DataFrame) -> list[CheckResult]:
    results: list[CheckResult] = []
    for col in ("공급단가", "공급금액"):
        if col not in supply.columns:
            continue
        numeric = pd.to_numeric(supply[col], errors="coerce")
        max_val = float(numeric.max()) if numeric.notna().any() else 0.0
        barcode_like = int((numeric > 1e12).sum())
        over_cap = int((numeric > PRICE_SANITY_MAX_KRW).sum())
        status = "FLAG" if over_cap > 0 or barcode_like > 0 else "PASS"
        results.append(
            CheckResult(
                name=f"price_sanity_{col}",
                status=status,
                detail=(
                    f"max={max_val:,.0f} KRW; over_cap={over_cap}; "
                    f"barcode_like(>1e12)={barcode_like}"
                ),
                metrics={"max": max_val, "over_cap": over_cap, "barcode_like": barcode_like},
            )
        )
    return results


def check_class1_anomaly(supply: pd.DataFrame, master: pd.DataFrame) -> list[CheckResult]:
    results: list[CheckResult] = []

    if "공급형태" in supply.columns and "공급단가" in supply.columns:
        hospital = supply[supply["공급형태"] == HOSPITAL_SUPPLY_FORM]
        h_null = _null_rate(hospital["공급단가"])
        h_zero = _zero_rate(hospital["공급단가"])
        results.append(
            CheckResult(
                name="class1_hospital_pricing",
                status="PASS",
                detail=(
                    f"Hospital segment ({HOSPITAL_SUPPLY_FORM}): "
                    f"price null={h_null:.2%}, zero={h_zero:.2%} "
                    f"(n={len(hospital):,})"
                ),
                metrics={"null_rate": h_null, "zero_rate": h_zero, "n": len(hospital)},
            )
        )
        form_dist = supply["공급형태"].value_counts(dropna=False).head(10).to_dict()
        results.append(
            CheckResult(
                name="class1_supply_form_distribution",
                status="PASS",
                detail="Top 공급형태 value counts recorded",
                metrics={"distribution": {str(k): int(v) for k, v in form_dist.items()}},
            )
        )

    if "공급구분" in supply.columns:
        discard = supply[supply["공급구분"] == DISCARD_SUPPLY_CLASS]
        receiver_cols = [
            c
            for c in ("공급받은자", "공급받은자 사업자등록번호", "요양기관기호(의료기관)")
            if c in supply.columns
        ]
        if len(discard) > 0 and receiver_cols:
            null_rates = {c: _null_rate(discard[c]) for c in receiver_cols}
            all_null = all(r >= 0.99 for r in null_rates.values())
            results.append(
                CheckResult(
                    name="class1_discard_receiver_nulls",
                    status="PASS" if all_null else "FLAG",
                    detail=f"Discard rows n={len(discard)}; receiver null rates: {null_rates}",
                    metrics={"n_discard": len(discard), "null_rates": null_rates},
                )
            )

    for col in ("공급자", "공급받은자", "거래처 코드", "요양기관기호(의료기관)"):
        if col in supply.columns:
            results.append(
                CheckResult(
                    name=f"class1_graph_cardinality_{col}",
                    status="PASS",
                    detail=f"{col} cardinality={supply[col].nunique(dropna=True):,}",
                    metrics={"cardinality": int(supply[col].nunique(dropna=True))},
                )
            )

    if "제조원국가" in master.columns:
        null_rate = _null_rate(master["제조원국가"])
        import_proxy = None
        if "업종" in master.columns:
            import_proxy = int((master["업종"] == IMPORT_BUSINESS_TYPE).sum())
        results.append(
            CheckResult(
                name="class1_import_proxy",
                status="FLAG" if null_rate > 0.9 else "PASS",
                detail=(
                    f"Master 제조원국가 null={null_rate:.2%}; "
                    f"import 업종 rows={import_proxy}"
                ),
                metrics={"null_rate": null_rate, "import_rows": import_proxy},
            )
        )

    # Multi-hop path feasibility: non-null rates on chain columns
    path_cols = [c for c in CLASS1_PATH_COLUMNS if c in supply.columns]
    if path_cols:
        null_rates = {c: round(_null_rate(supply[c]), 4) for c in path_cols}
        min_fill = min(1.0 - v for v in null_rates.values())
        results.append(
            CheckResult(
                name="class1_path_feasibility",
                status="PASS" if min_fill > 0.5 else "FLAG",
                detail=f"Supply chain column fill rates: {null_rates}",
                metrics={"null_rates": null_rates, "min_fill_rate": min_fill},
            )
        )

    # UDI-PI / lot / serial trace field presence
    trace_cols = [c for c in CLASS1_TRACE_COLUMNS if c in supply.columns]
    if trace_cols:
        trace_nulls = {c: round(_null_rate(supply[c]), 4) for c in trace_cols}
        results.append(
            CheckResult(
                name="class1_trace_field_nulls",
                status="PASS",
                detail=f"Trace field null rates: {trace_nulls}",
                metrics={"null_rates": trace_nulls},
            )
        )
    else:
        results.append(
            CheckResult(
                name="class1_trace_fields_missing",
                status="FLAG",
                detail="No UDI-PI trace columns found in supply profile set",
                metrics={"expected": list(CLASS1_TRACE_COLUMNS)},
            )
        )

    if "공급구분" in supply.columns:
        class_dist = supply["공급구분"].value_counts(dropna=False).head(15).to_dict()
        results.append(
            CheckResult(
                name="class1_supply_class_distribution",
                status="PASS",
                detail="Top 공급구분 value counts recorded",
                metrics={"distribution": {str(k): int(v) for k, v in class_dist.items()}},
            )
        )

    if "공급형태" in supply.columns and "공급단가" in supply.columns and "공급내역기준연월" in supply.columns:
        hospital = supply[supply["공급형태"] == HOSPITAL_SUPPLY_FORM]
        if len(hospital) > 0:
            monthly = (
                hospital.groupby("공급내역기준연월")["공급단가"]
                .apply(lambda s: float(s.isna().mean()))
                .to_dict()
            )
            results.append(
                CheckResult(
                    name="class1_hospital_price_null_by_month",
                    status="PASS",
                    detail=f"Hospital price null rate by month ({len(monthly)} months)",
                    metrics={
                        "monthly_null_rate": {str(k): round(v, 4) for k, v in monthly.items()}
                    },
                )
            )

    if "최초접수일자" in supply.columns and "공급일자" in supply.columns:
        both = supply[["최초접수일자", "공급일자"]].dropna(how="any")
        lag_available = len(both)
        results.append(
            CheckResult(
                name="class1_receipt_vs_supply_dates",
                status="PASS" if lag_available > 0 else "FLAG",
                detail=(
                    f"Rows with both 최초접수일자 and 공급일자: {lag_available:,} "
                    f"({lag_available / max(len(supply), 1):.2%})"
                ),
                metrics={
                    "n_both_present": lag_available,
                    "fraction": lag_available / max(len(supply), 1),
                },
            )
        )

    return results


def _yyyymm_to_index(val: object) -> int | None:
    s = str(val).strip().split(".")[0]
    if len(s) >= 6 and s[:6].isdigit():
        y, m = int(s[:4]), int(s[4:6])
        if 1 <= m <= 12:
            return y * 12 + m
    return None


def check_class2_forecast(
    supply: pd.DataFrame, master: pd.DataFrame | None = None
) -> list[CheckResult]:
    results: list[CheckResult] = []

    for col in ("공급일자", "공급내역기준연월"):
        if col not in supply.columns:
            continue
        series = supply[col].dropna()
        results.append(
            CheckResult(
                name=f"class2_date_coverage_{col}",
                status="PASS",
                detail=(
                    f"{col}: n_unique={series.nunique():,}, "
                    f"min={series.min()}, max={series.max()}"
                ),
                metrics={
                    "n_unique": int(series.nunique()),
                    "min": str(series.min()),
                    "max": str(series.max()),
                },
            )
        )

    for col in ("사용기한", "제조연월"):
        if col in supply.columns:
            nr = _null_rate(supply[col])
            status = "FLAG" if col == "제조연월" and nr > 0.5 else "PASS"
            results.append(
                CheckResult(
                    name=f"class2_expiry_field_{col}",
                    status=status,
                    detail=f"{col} null rate={nr:.2%}",
                    metrics={"null_rate": nr},
                )
            )

    if "공급형태" in supply.columns and "공급단가" in supply.columns:
        b2b_label = "제조ㆍ수입ㆍ판매(임대)에 공급"
        b2b = supply[supply["공급형태"] == b2b_label]
        if len(b2b) > 0:
            zr = _zero_rate(b2b["공급단가"])
            results.append(
                CheckResult(
                    name="class2_b2b_zero_pricing",
                    status="PASS",
                    detail=f"B2B zero-pricing rate={zr:.2%} (n={len(b2b):,})",
                    metrics={"zero_rate": zr, "n": len(b2b)},
                )
            )

    if "품목군" in supply.columns and "공급내역기준연월" in supply.columns:
        months_per_group = (
            supply.groupby("품목군")["공급내역기준연월"].nunique().to_dict()
        )
        results.append(
            CheckResult(
                name="class2_months_per_item_group",
                status="PASS",
                detail="Unique 공급내역기준연월 per 품목군",
                metrics={
                    "months_per_group": {str(k): int(v) for k, v in months_per_group.items()}
                },
            )
        )

    if "공급내역기준연월" in supply.columns:
        monthly_counts = supply["공급내역기준연월"].value_counts().sort_index()
        results.append(
            CheckResult(
                name="class2_monthly_row_counts",
                status="PASS",
                detail=f"Row counts for {len(monthly_counts)} distinct months",
                metrics={
                    "monthly_rows": {str(k): int(v) for k, v in monthly_counts.items()}
                },
            )
        )
        if "공급금액" in supply.columns:
            amt = pd.to_numeric(supply["공급금액"], errors="coerce")
            amt = amt.where(amt <= PRICE_SANITY_MAX_KRW)
            monthly_amt = (
                pd.DataFrame({"m": supply["공급내역기준연월"], "a": amt})
                .groupby("m")["a"]
                .sum()
                .to_dict()
            )
            results.append(
                CheckResult(
                    name="class2_monthly_amount_sums",
                    status="PASS",
                    detail=f"Sanitized amount sums for {len(monthly_amt)} months",
                    metrics={
                        "monthly_amount": {str(k): float(v) for k, v in monthly_amt.items()}
                    },
                )
            )

    udi_col = "UDI-DI 일련번호"
    month_col = "공급내역기준연월"
    if udi_col in supply.columns and month_col in supply.columns:
        active = supply[[udi_col, month_col]].dropna()
        if len(active) > 0:
            udi_month_sets = (
                active.groupby(udi_col)[month_col]
                .apply(lambda s: sorted({_yyyymm_to_index(v) for v in s if _yyyymm_to_index(v)}))
            )
            gap_months_list: list[int] = []
            udis_long_gap = 0
            for indices in udi_month_sets:
                if len(indices) < 2:
                    continue
                for i in range(1, len(indices)):
                    gap = indices[i] - indices[i - 1] - 1
                    gap_months_list.append(gap)
                    if gap >= CLASS2_SILENCE_GAP_MONTHS:
                        udis_long_gap += 1
                        break
            n_udis_multi = sum(1 for idx in udi_month_sets if len(idx) >= 2)
            pct_long = udis_long_gap / max(n_udis_multi, 1)
            median_gap = float(pd.Series(gap_months_list).median()) if gap_months_list else 0.0
            results.append(
                CheckResult(
                    name="class2_udi_month_gap_summary",
                    status="FLAG" if pct_long > 0.3 else "PASS",
                    detail=(
                        f"UDIs with >={CLASS2_SILENCE_GAP_MONTHS}mo gap: "
                        f"{udis_long_gap}/{n_udis_multi} ({pct_long:.2%}); "
                        f"median inter-month gap={median_gap:.1f}"
                    ),
                    metrics={
                        "udis_with_long_gap": udis_long_gap,
                        "udis_with_multi_months": n_udis_multi,
                        "pct_long_gap": pct_long,
                        "median_gap_months": median_gap,
                    },
                )
            )

    if "공급받은자" in supply.columns and udi_col in supply.columns and month_col in supply.columns:
        cust_div = (
            supply.groupby([udi_col, month_col])["공급받은자"]
            .nunique()
            .describe()
            .to_dict()
        )
        results.append(
            CheckResult(
                name="class2_customer_diversity_per_udi_month",
                status="PASS",
                detail=(
                    f"Receivers per UDI-month: mean={cust_div.get('mean', 0):.2f}, "
                    f"max={cust_div.get('max', 0):.0f}"
                ),
                metrics={k: float(v) for k, v in cust_div.items()},
            )
        )

    if master is not None and not master.empty:
        for col in CLASS2_LIFECYCLE_COLUMNS:
            if col in master.columns:
                nr = _null_rate(master[col])
                results.append(
                    CheckResult(
                        name=f"class2_master_lifecycle_{col}",
                        status="PASS" if nr < 0.9 else "FLAG",
                        detail=f"Master {col} null rate={nr:.2%}",
                        metrics={"null_rate": nr},
                    )
                )
            else:
                results.append(
                    CheckResult(
                        name=f"class2_master_lifecycle_{col}",
                        status="FLAG",
                        detail=f"Master lifecycle column missing: {col}",
                        metrics={"missing": True},
                    )
                )

    return results


def _hhi(shares: pd.Series) -> float:
    return float((shares**2).sum() * 10000)


def check_class3_impact(supply: pd.DataFrame) -> list[CheckResult]:
    results: list[CheckResult] = []

    if "품목군" not in supply.columns:
        return results

    amount_col = "공급금액" if "공급금액" in supply.columns else None
    supplier_col = "공급자" if "공급자" in supply.columns else None
    numeric_amount = None
    if amount_col:
        numeric_amount = pd.to_numeric(supply[amount_col], errors="coerce")
        numeric_amount = numeric_amount.where(numeric_amount <= PRICE_SANITY_MAX_KRW)

    for group, gdf in supply.groupby("품목군"):
        subst = int(gdf["모델일련번호"].nunique()) if "모델일련번호" in gdf.columns else 0
        udi_n = int(gdf["UDI-DI 일련번호"].nunique()) if "UDI-DI 일련번호" in gdf.columns else 0
        hospital_n = (
            int(gdf["요양기관기호(의료기관)"].nunique())
            if "요양기관기호(의료기관)" in gdf.columns
            else 0
        )
        hhi_val = None
        top3_share = None
        if amount_col and supplier_col and numeric_amount is not None:
            idx = gdf.index
            amt_by_supplier = (
                pd.DataFrame({"supplier": gdf[supplier_col], "amt": numeric_amount.loc[idx]})
                .groupby("supplier")["amt"]
                .sum()
            )
            total = amt_by_supplier.sum()
            if total > 0:
                shares = amt_by_supplier / total
                hhi_val = _hhi(shares)
                top3_share = float(shares.nlargest(3).sum())

        results.append(
            CheckResult(
                name=f"class3_item_group_{group}",
                status="PASS",
                detail=(
                    f"품목군={group}: models={subst}, udi_di={udi_n}, "
                    f"hospitals={hospital_n}"
                    + (
                        f", HHI={hhi_val:.1f}, top3_share={top3_share:.2%}"
                        if hhi_val is not None
                        else ""
                    )
                ),
                metrics={
                    "item_group": str(group),
                    "unique_models": subst,
                    "unique_udi_di": udi_n,
                    "unique_hospitals": hospital_n,
                    "hhi_amount": hhi_val,
                    "top3_share": top3_share,
                },
            )
        )

    for col in ("등급", "인체이식형 의료기기여부", "추적관리대상", "희소의료기기여부"):
        if col in supply.columns:
            nr = _null_rate(supply[col])
            results.append(
                CheckResult(
                    name=f"class3_clinical_flag_{col}",
                    status="PASS" if nr < 0.01 else "FLAG",
                    detail=f"{col} null rate={nr:.2%}",
                    metrics={"null_rate": nr},
                )
            )

    return results


def check_class3_master_fields(master: pd.DataFrame) -> list[CheckResult]:
    """Commercial / substitutability fields on master (exportable null rates)."""
    results: list[CheckResult] = []
    for col in CLASS3_MASTER_COMMERCIAL_COLUMNS:
        if col in master.columns:
            nr = _null_rate(master[col])
            results.append(
                CheckResult(
                    name=f"class3_master_field_{col}",
                    status="PASS" if nr < 0.5 else "FLAG",
                    detail=f"Master {col} null rate={nr:.2%}",
                    metrics={"null_rate": nr},
                )
            )
        else:
            results.append(
                CheckResult(
                    name=f"class3_master_field_{col}",
                    status="FLAG",
                    detail=f"Master column missing: {col}",
                    metrics={"missing": True},
                )
            )
    return results
