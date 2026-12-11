# EWS MIS Dashboard

A Streamlit port of the Excel-based Early Warning System (EWS) MIS model —
reads a daily telematics CSV, recomputes the full scorecard fresh every run,
and displays it. No data is stored inside the app; nothing is editable in
the UI — it's a pure read-only view of whatever is in the CSV.

## How to run

```bash
pip install -r requirements.txt
streamlit run app.py
```

Then, each day:
1. Overwrite `data/raw_data.csv` with your latest export (or point the
   sidebar "CSV file path" field at wherever your file lives).
2. Click "🔄 Reload data" in the sidebar (or just restart the app).

A working sample (`data/raw_data_sample.csv`) is included so you can run
the app immediately — see "About the sample data" below for what's real
vs. synthetic in it.

## Project structure

```
.
├── app.py                  # Streamlit dashboard (5 tabs, see below)
├── config.py               # ALL column names + thresholds — edit here only
├── engine/
│   ├── data_loader.py      # reads & validates the CSV, applies config.COLUMNS renaming
│   ├── aggregator.py       # per-vehicle EWS Summary metrics + the 11 flags
│   ├── flags.py            # F1-F11 flag logic, kept separate for easy testing
│   └── scoring.py          # Battery/Earning/Credit sub-scores, Composite, TVR comparison
├── data/
│   └── raw_data.csv        # <- overwrite this daily
└── requirements.txt
```

## If your CSV column names differ

Open `config.py` and edit the `COLUMNS` dict — it maps a logical name used
throughout the code (left) to your actual CSV column header (right). Nothing
else needs to change. If a required column is missing, the app will tell you
exactly which one and what name it expected, instead of failing midway
through a calculation.

## CSV schema

**Required on every row** (telematics, one row per vehicle per day):
`iot_device_id` (or whatever you set as `vehicle_id`), `source_date_local`,
`kms_travelled`, `range`, `ride_hours`, `soc_ride_start`, `soc_ride_end`,
`kwh_charged_from_epump`, `successful_fast_charges`, `partial_fast_charges`,
`unsuccessful_fast_charges`, `Total Charges`, `billed_ppu_unpaid_amount_post_tax`,
`billed_ppu_unpaid_sessions`, `uptime percentage`.

**Optional** (static per vehicle — only needs a value once, the app takes
the most recent non-null value per vehicle): `customer_name`, `reg_no`,
`vehicle_type`, plus the credit-bucket fields (`vehicle_age_years`,
`residence_type`, `residence_vintage_years`, `applicant_age`,
`dl_experience_years`, `cibil_score`, `enquiries_6m`, `dpd_history`,
`emi_coverage_ratio`) and TVR fields (`tvr_stated_km_per_day`,
`tvr_stated_daily_income`). Any tab that needs data you haven't provided
yet (Credit Score, TVR Verification) will just show 0/blank for those rows
rather than erroring.

## Key assumptions made while porting the Excel model

These were resolved together while reviewing the original workbook — listed
here so the logic is traceable back to a decision, not a silent guess:

1. **Grouping key**: the original Excel had a broken (`#REF!`) identifier
   column; `iot_device_id` is used as the vehicle/customer key.
2. **F1 (Sharp Util Drop)**: implemented per the documented rule (Util
   Change % ≤ −30%) — the live Excel formula had a copy-paste bug pointing
   at the wrong column/threshold.
3. **Flag count**: locked at **11 flags** (F1–F11). F12/F13 exist as
   threshold tables in "Scoring Methodology" but were never wired up as
   real flags in the live sheet, and are intentionally excluded here.
4. **F5/F6 (Idle 3–7 / >7 days)**: kept as *driving*-inactivity (days since
   last working day), matching the live formula — not charging-inactivity,
   despite a mismatched note in the documentation sheet.
5. **F9 (Fail Rate)**: fixed to unsuccessful ÷ **total** charges (the live
   EWS Summary formula divided by *successful* charges by mistake;
   "Customer Detail" sheet's version was already correct and is the one
   ported here).
6. **F10 (Unpaid Dues)**: the undocumented "Wallet/Top-up Inactivity"
   column in the original sheet was determined to actually be F10 itself,
   mislabeled and pointed at a broken external link. Implemented directly
   as `billed_ppu_unpaid_amount_post_tax > 0`.
7. **Monthly earning estimate**: computed as `daily estimate × actual
   working days observed`, per the explicit instruction in "Scoring
   Methodology" ("do NOT multiply by 26 calendar days"). The original
   sheet approximated this as `daily × 30 × working-day%`, which is only
   equivalent when the observation window is exactly 30 days.
8. **Credit score "Overdue" sub-metric**: no threshold table exists for
   this anywhere in the source workbook — the live formula hardcodes it to
   4/4. Same default used here (`config.OVERDUE_SCORE_DEFAULT`), clearly
   flagged as an assumption to revisit if real overdue data becomes
   available.
9. **Credit score "Enquiries" gap (4–5 enquiries)**: thresholds only
   defined 0, 1–3, and >5 — the 4–5 gap is filled with a score of 2
   (moderate), as a reasonable interpolation.
10. **Rolling 7-day windows anchor on the latest date present in the data**,
    not wall-clock "today" — deliberately more robust against the daily
    upload running a day behind, which would otherwise silently shift the
    window using Excel's original `TODAY()`-based formulas.
11. **TVR Verification**: only the *observed* side (AKM, daily-income
    proxy) is computed from telematics. The original sheet's "Stated"
    values were always manually typed, never formula-driven — same here,
    they come straight from your CSV's `tvr_stated_*` columns.

## About the sample data (`data/raw_data_sample.csv`)

The telematics columns (kms travelled, SOC, charging, uptime, etc.) are
**real values** extracted from your uploaded workbook's "Raw Data" sheet —
9 vehicles, ~7–11 weeks of history each. The customer/credit/TVR columns
(name, Reg No, CIBIL score, residence info, TVR stated values, etc.) are
**synthetic placeholders** — that data never existed anywhere in the
original workbook, so it's randomly generated here purely so every tab in
the dashboard has something to display. Replace `data/raw_data.csv` with
your real wide CSV (telematics + master + credit + TVR columns together)
whenever it's ready — no code changes needed as long as the column names
in `config.py` match.
