"""
Central configuration for the EWS MIS Dashboard.

If your CSV uses different column names than the defaults below, change them
HERE ONLY -- nothing else in the codebase needs to change.
"""

# ---------------------------------------------------------------------------
# FILE PATH -- the one thing you'll touch every day
# ---------------------------------------------------------------------------
DAILY_CSV_PATH = "data/telemetry.csv"
MASTER_CSV_PATH = "data/master.csv"

# ---------------------------------------------------------------------------
# COLUMN MAP -- maps "logical name used in the code" -> "actual column name in your CSV"
# ---------------------------------------------------------------------------
# Telemetry CSV column map: logical name -> actual column name in the downloaded telemetry file.
# Master CSV columns (reg_no, customer_name, credit, TVR fields) already use logical names
# and need no renaming.
COLUMNS = {
    # --- join keys (present in telemetry download with these names) ---
    "customer_name": "org_name",
    "reg_no": "vehicle_registration_no",

    # --- telematics (required) ---
    "date": "source_date_local",
    "kms_travelled": "kms_travelled",
    "range": "range",
    "ride_hours": "ride_hours",
    "soc_ride_start": "soc_ride_start",
    "soc_ride_end": "soc_ride_end",
    "kwh_charged": "kwh_charged_from_epump",
    "successful_charges": "successful_fast_charges",
    "partial_charges": "partial_fast_charges",
    "unsuccessful_charges": "unsuccessful_fast_charges",
    "total_charges": "Total Charges",
    "unpaid_amount": "billed_ppu_unpaid_amount_post_tax",
    "unpaid_sessions": "billed_ppu_unpaid_sessions",
    "uptime_pct": "uptime percentage",
}

# Master CSV column map: logical name -> actual column name in the master file.
# Update if your master CSV uses different headers.
MASTER_COLUMNS = {
    "reg_no": "reg_no",
    "customer_name": "customer_name",
    "customer_type": "vehicle_type",
    "cibil_score": "cibil_score",
    "enquiries_6m": "enquiries_6m",
    "dpd_history": "dpd_history",
    "emi_coverage_ratio": "emi_coverage_ratio",
    "EMI": "EMI",
    "tvr_stated_km_per_day": "tvr_stated_km_per_day",
    "tvr_stated_daily_income": "tvr_stated_daily_income",
}

# ---------------------------------------------------------------------------
# THRESHOLDS -- from "Scoring Methodology" / "Credit Score Breakdown" sheets
# ---------------------------------------------------------------------------

# Flag-level thresholds (F1-F11)
WORKING_DAY_KM_THRESHOLD = 30        # a "working day" = kms_travelled > 30
SHARP_UTIL_DROP_PCT = -0.30          # F1: util change <= this
MILD_UTIL_DROP_LOW = -0.30           # F2: between this and...
MILD_UTIL_DROP_HIGH = -0.10          # ...this
LOW_WORK_DAY_PCT = 0.50              # F4
INACTIVITY_SHORT_MIN = 3             # F5: 3-7 days
INACTIVITY_SHORT_MAX = 7
INACTIVITY_LONG = 7                  # F6: > 7 days
NO_CHARGE_DAYS = 5                   # F8: days since last charge >=
CHARGE_FAIL_RATE_PCT = 0.20          # F9: unsuccessful/total >
LOW_UPTIME_PCT = 85                  # F11

RISK_HIGH = 5     # risk score >= this -> "High"
RISK_MEDIUM = 3   # risk score >= this -> "Medium"  (else "Low")
TOTAL_FLAGS = 11  # locked at 11 (F12/F13 excluded per decision)

# Battery & Asset sub-score thresholds (each 0-4)
SOC_THRESHOLDS = [(80, 4), (60, 3), (40, 2), (0, 0)]      # >= value -> score
UPTIME_THRESHOLDS = [(95, 4), (85, 3), (0, 2)]
RANGE_THRESHOLDS = [(130, 4), (100, 3), (70, 2), (0, 0)]

# Earning Proxy sub-score thresholds (each 0-4)
AKM_THRESHOLDS = [(120, 4), (80, 3), (50, 2), (0, 0)]
DAILY_EARN_THRESHOLDS = [(1800, 4), (1200, 3), (800, 2), (0, 0)]
DAYS_SINCE_CHARGE_SCORE = [(0, 4), (2, 3), (5, 2), (7, 1), (999999, 0)]  # <= value -> score

EARNING_RATE_PER_KM = 15  # Rs 15/km proxy used throughout the model

# Credit score sub-thresholds (CB bucket only, each 0-4)
CIBIL_THRESHOLDS = [(700, 4), (650, 3), (600, 2)]               # >= value -> score; "NTC" -> 3
CIBIL_NTC_SCORE = 3
ENQUIRIES_THRESHOLDS = [(0, 4), (3, 3), (5, 2)]                 # <= value -> score; > 5 -> 0
DPD_SCORES = {"none": 4, "60": 2, "90": 0}
EMI_COVERAGE_THRESHOLDS = [(3.0, 4), (2.5, 3), (2.0, 2)]        # >= value -> score, else 0

# Composite weights (out of 100)
COMPOSITE_MAX_EWS = 40
COMPOSITE_MAX_BATTERY = 20
COMPOSITE_MAX_EARNING = 20
COMPOSITE_MAX_CREDIT = 20

# Final rating bands (risk-style label on composite score, from Portfolio Scorecard formula)
RATING_BANDS = [(85, "Low"), (75, "Medium"), (50, "High"), (0, "Critical")]
