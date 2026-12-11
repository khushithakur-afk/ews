"""
Loads the daily telemetry CSV and the master (non-telemetry) CSV separately,
then merges them on vehicle registration number and customer name.
"""
import os
import pandas as pd
import config as cfg


REQUIRED_LOGICAL_COLUMNS = [
    "vehicle_id", "date", "kms_travelled", "range", "ride_hours",
    "soc_ride_start", "soc_ride_end", "kwh_charged",
    "successful_charges", "partial_charges", "unsuccessful_charges",
    "total_charges", "unpaid_amount", "unpaid_sessions", "uptime_pct",
]

# Static per-vehicle fields loaded from master CSV; used by get_master_data
OPTIONAL_LOGICAL_COLUMNS = [
    "customer_name", "reg_no", "customer_type",
    "cibil_score", "enquiries_6m", "dpd_history", "emi_coverage_ratio", "EMI",
    "tvr_stated_km_per_day", "tvr_stated_daily_income",
]


def _load_telemetry(csv_path: str) -> pd.DataFrame:
    df = pd.read_csv(csv_path)

    rename_map = {}
    missing_required = []
    for logical, actual in cfg.COLUMNS.items():
        if actual in df.columns:
            rename_map[actual] = logical
        elif logical in REQUIRED_LOGICAL_COLUMNS:
            missing_required.append(f"{logical} (expected CSV column: '{actual}')")

    if missing_required:
        raise ValueError(
            "Your telemetry CSV is missing required columns:\n  - "
            + "\n  - ".join(missing_required)
            + "\n\nCheck the column names in config.py (COLUMNS dict) match your CSV exactly."
        )

    df = df.rename(columns=rename_map)

    # vehicle_id = vehicle registration number
    if "reg_no" in df.columns:
        df["vehicle_id"] = df["reg_no"].astype(str)

    join_keys = [c for c in ["customer_name", "reg_no"] if c in df.columns]
    keep_cols = [c for c in REQUIRED_LOGICAL_COLUMNS + join_keys if c in df.columns]
    df = df[keep_cols].copy()

    df["date"] = pd.to_datetime(df["date"], errors="coerce")

    numeric_cols = [
        "kms_travelled", "range", "ride_hours", "soc_ride_start", "soc_ride_end",
        "kwh_charged", "successful_charges", "partial_charges", "unsuccessful_charges",
        "total_charges", "unpaid_amount", "unpaid_sessions", "uptime_pct",
    ]
    for col in numeric_cols:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    return df


def _load_master(csv_path: str) -> pd.DataFrame:
    df = pd.read_csv(csv_path)

    rename_map = {actual: logical for logical, actual in cfg.MASTER_COLUMNS.items() if actual in df.columns}
    df = df.rename(columns=rename_map)

    df = (df.sort_values("reg_no") if "reg_no" in df.columns else df)
    df = df.drop_duplicates(subset=["reg_no"], keep="last").reset_index(drop=True)

    numeric_cols = [
        "enquiries_6m", "emi_coverage_ratio", "EMI",
        "tvr_stated_km_per_day", "tvr_stated_daily_income",
    ]
    for col in numeric_cols:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    return df


def load_raw_data(telemetry_path: str = None, master_path: str = None) -> pd.DataFrame:
    """
    Loads the telemetry CSV and master CSV separately, merges them on
    reg_no (vehicle registration number), and returns a single DataFrame.
    """
    tele = _load_telemetry(telemetry_path or cfg.DAILY_CSV_PATH)

    m_path = master_path or cfg.MASTER_CSV_PATH
    if m_path and os.path.exists(m_path):
        master = _load_master(m_path)
        if "reg_no" in tele.columns and "reg_no" in master.columns:
            tele = tele.merge(master, on="reg_no", how="left", suffixes=("", "_master"))

    return tele


def get_master_data(df: pd.DataFrame) -> pd.DataFrame:
    """
    Pulls one row per vehicle_id with the static fields — takes the most
    recent non-null value per vehicle.
    """
    static_cols = [c for c in OPTIONAL_LOGICAL_COLUMNS if c in df.columns]
    if not static_cols:
        return pd.DataFrame({"vehicle_id": df["vehicle_id"].unique()})

    sorted_df = df.sort_values("date")
    master = (
        sorted_df.groupby("vehicle_id")[static_cols]
        .last()
        .reset_index()
    )
    return master