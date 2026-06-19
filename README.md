# NIDS On-Site Kit

Portable, air-gapped validation environment for the NIDS on-site visit.

## Build (developer machine, requires network once)

```powershell
cd nids-onsite-kit
.\build_kit.ps1
```

This downloads embeddable Python 3.11, offline wheels, and copies scripts plus reference docs into `kit/`.

Zip the entire `nids-onsite-kit` folder for email delivery.

## On-site (no network)

1. Unzip the kit.
2. Place Excel files under `data/`:
   - `data/master/` — registration / master workbook(s)
   - `data/supply/` — supply transaction workbook(s)
3. Run `run.bat --smoke` then `run.bat`.
4. Review `reports/` and fill `QUESTIONS_ANSWERED.md`.

**Data layout:** Role comes from the subfolder (`master` vs `supply`), not from sheet names. Within each workbook, Sheet1 has column headers; later sheets are row continuations (same columns, no repeated header). The kit loads and concatenates all data sheets automatically.

**Legacy:** If `data/master/` and `data/supply/` are absent, you can still drop `.xlsx` files directly in `data/`; the kit falls back to column-based file classification (slower, less reliable for multi-sheet splits).

See [RUNBOOK.md](RUNBOOK.md) for the 2-hour timeline.

## Developer run (from repo root)

```powershell
pip install -r nids-onsite-kit/kit/requirements-onsite.txt
python scripts/onsite_validate.py --data-dir shared_data --output nids-onsite-kit/reports
```

Note: Excel files are gitignored; place workbooks in `data/master/` and `data/supply/` (recommended), or in `shared_data/` for developer runs.
