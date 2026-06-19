# NIDS On-Site Visit — 2-Hour Runbook

## Before the visit

1. Email the zipped `nids-onsite-kit` folder to the NIDS contact.
2. Ask NIDS IT to unzip and run `run.bat --smoke` on a test machine (no Excel required).
3. Confirm how analysis results may leave the building (print, photo, minutes).

## Kit layout

```
nids-onsite-kit/
  run.bat              # double-click or CLI entry
  run.ps1              # PowerShell alternative
  python/              # portable Python (after build_kit.ps1)
  wheels/              # offline pip wheels
  kit/scripts/         # validation code
  data/
    master/            # master registration .xlsx
    supply/            # supply transaction .xlsx
  reports/             # output reports and figures
```

**Multi-sheet workbooks:** Put the full extract in the appropriate subfolder. Sheet1 has headers; additional sheets are row continuations (no repeated header). Sheet names do not matter — the kit loads every data sheet in the file.

## On-site timeline

| Time | Task | Owner |
|------|------|-------|
| 0:00–0:10 | Unzip kit; run `run.bat --smoke` | You |
| 0:10–0:20 | NIDS copies Excel into `data\master\` and `data\supply\`; confirm periods | Joint |
| 0:20–0:35 | `run.bat` (full validation) or `run.bat --phase discover,schema` | You |
| 0:35–0:55 | Review join results in console + `reports/onsite_report_*.md` | You |
| 0:55–1:15 | Review class 1/2/3 sections; open `reports/figures/` | You |
| 1:15–1:30 | Walk through FLAGS; fill `QUESTIONS_ANSWERED.md` with NIDS | Joint |
| 1:30–1:50 | Re-run after clarifications if needed | You |
| 1:50–2:00 | Photo `executive_summary_*.md` and `figures/validation_summary.png` | Joint |

## Commands

```bat
REM Environment smoke test (no data)
run.bat --smoke

REM Full validation (default paths: data\ and reports\)
run.bat

REM Custom data folder
run.bat --data-dir D:\nids\excel --output D:\nids\reports

REM Partial phases (save time)
run.bat --phase discover,schema,join
```

## If time runs short

Skip full column profiling — the kit profiles **key columns only** by default.

Priority order:

1. Discovery + join keys (FAIL = stop modeling)
2. 3-key join match rate
3. Price sanity + hospital pricing segment
4. Class-specific spot checks

## Handoff without export

1. Console summary (PASS/FLAG/FAIL counts) + `reports/run_log_*.txt`
2. `reports/executive_summary_YYYY-MM-DD.md` — one page
3. `reports/onsite_summary_YYYY-MM-DD.json` — full checks + `exports` block
4. `reports/onsite_exports_YYYY-MM-DD.json` — class aggregates only (for offsite modeling)
5. `reports/figures/validation_summary.png` — photograph
6. `QUESTIONS_ANSWERED.md` — typed during meeting
7. Verbal debrief with NIDS scribe if allowed

**Zip `reports/` only — never export `data/` (raw Excel).**

Class checks run in order: Class 1 → Class 3 → Class 2 (see report §7).

Do **not** expect Slack or network access on-site.

## Troubleshooting

| Issue | Action |
|-------|--------|
| `Portable Python not found` | Kit was not built; run `build_kit.ps1` before zipping |
| No xlsx under `data/master/` or `data/supply/` | FAIL discovery — confirm paths with NIDS (legacy flat `data/*.xlsx` also supported) |
| Supply row count looks like one sheet only | Workbook split across sheets — ensure files are under `data/supply/` so continuation sheets load |
| Join rate 0% before clean | Expected on raw keys; check cleaned 3-key join line |
| Very slow read | Confirm `python-calamine` in smoke test; use fewer split files first |
| matplotlib missing | Figures skipped; markdown reports still generated |
