# Known Drift — Top7 Baseline vs Documentation

Use as regression expectations on representative splits. **Not** hardcoded production assumptions.

## Sheet names and multi-sheet splits

| Source | Supply data tab |
|--------|-----------------|
| `DATA_LAYER.md` | `공급내역 실제자료` |
| Observed top7 | `공급내역 보고자료` |
| Overview/metadata | `개요` or `표지` (not for modeling) |

**On-site kit (recommended layout):** Place workbooks in `data/master/` and `data/supply/`. Role is inferred from the folder, not sheet names. Within each file, Sheet1 has headers; later sheets are row continuations without a repeated header — the kit concatenates all data sheets.

**Legacy flat `data/*.xlsx`:** Falls back to column/name heuristics (sheet name contains `공급내역`, or header has `공급일자` + `공급수량`). Does not handle headerless continuation sheets reliably.

## Join keys

| Dataset | Columns |
|---------|---------|
| Master | `의료기기품목일련번호`, `모델일련번호`, `UDIDI일련번호` |
| Supply | `의료기기품목일련번호`, `모델일련번호`, `UDI-DI 일련번호` |

**Critical:** Supply keys often load as float strings (`1212681.0`). Naive join = **0%** overlap. Strip `.0` before join.

**Inflation if wrong key:**

- UDI-only: ~+5% rows (top7: 104.86%)
- Item+model only: ~+163% rows (top7: 262.59%)
- 3-key composite: **100%** match on top7

## Missingness proxies

| Field | Top7 observation | Modeling proxy |
|-------|------------------|----------------|
| Master `제조원국가` | 100% null | Master `업종` = `수입업` or supply `제조업체명` |
| Master `유효기간` | 100% null | Supply `사용기한` (~93% populated) |
| Supply `제조연월` | 90.52% null | Use `사용기한` for shelf-life |
| Supply `공급단가` (global) | 21.51% null | Filter `공급형태` = `의료기관에 공급` (~7% null) |

## Price anomalies

- Max `공급단가` on top7: **8,809,177,043,399 KRW** — GS1 barcode in price field
- Kit flags values > 50M KRW and > 1e12

## Business rules (validated on top7)

- `공급구분` = `폐기`: receiver fields 100% null
- B2B `공급형태` = `제조ㆍ수입ㆍ판매(임대)에 공급`: high zero-pricing (~83%)
- Hospital segment: reliable commercial prices for Classes 1 and 2

## Column count reference

- Master: **93** columns
- Supply: **71** columns

Flag if delta > 5 from reference counts.
