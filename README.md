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
2. Place Excel files in `data/`.
3. Run `run.bat --smoke` then `run.bat`.
4. Review `reports/` and fill `QUESTIONS_ANSWERED.md`.

See [RUNBOOK.md](RUNBOOK.md) for the 2-hour timeline.

## Developer run (from repo root)

```powershell
pip install -r nids-onsite-kit/kit/requirements-onsite.txt
python scripts/onsite_validate.py --data-dir shared_data --output nids-onsite-kit/reports
```

Note: Excel files are gitignored; place workbooks in `shared_data/` or `nids-onsite-kit/data/` locally.
