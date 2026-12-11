"""
Builds the per-vehicle EWS Summary table from daily raw telematics rows.

This ports the logic from the "EWS Summary" / "Customer Detail" sheets:
each row in the output = one vehicle, aggregated across all its daily rows.

Rolling 7-day windows anchor on the LATEST DATE PRESENT IN THE DATA (not
wall-clock today). This is deliberately more robust than the original
sheet's TODAY()-based formulas: if the daily upload runs a little behind,
TODAY() would silently shift the window and produce wrong numbers, whereas
anchoring on the data's own max date always reflects "as of the most recent
day we actually have data for."
"""
import pandas as pd
import config as cfg
from engine import flags as flag_defs


def _last7_window(anchor_date):
    start = anchor_date - pd.Timedelta(days=6)
    return start, anchor_date


def _prev7_window(anchor_date):
    start = anchor_date - pd.Timedelta(days=13)
    end = anchor_date - pd.Timedelta(days=7)
    return start, end


def build_vehicle_summary(df: pd.DataFrame) -> pd.DataFrame:
    """
    df: output of data_loader.load_raw_data() -- one row per vehicle per day.
    Returns: one row per vehicle_id with all EWS Summary metrics + flags + scores.
    """
    anchor_date = df["date"].max()
    l7_start, l7_end = _last7_window(anchor_date)
    p7_start, p7_end = _prev7_window(anchor_date)

    rows = []
    for vehicle_id, g in df.groupby("vehicle_id"):
        g = g.dropna(subset=["date"])
        working_days_mask = g["kms_travelled"] > cfg.WORKING_DAY_KM_THRESHOLD
        charging_mask = g["kwh_charged"] > 0

        total_days = len(g)
        working_days = working_days_mask.sum()
        work_day_pct = (working_days / total_days) if total_days else 0
        total_kms = g["kms_travelled"].sum()

        l7_work_mask = (g["date"] >= l7_start) & (g["date"] <= l7_end) & working_days_mask
        p7_work_mask = (g["date"] >= p7_start) & (g["date"] <= p7_end) & working_days_mask
        l7d_avg_km = g.loc[l7_work_mask, "kms_travelled"].mean()
        p7d_avg_km = g.loc[p7_work_mask, "kms_travelled"].mean()
        l7d_avg_km = 0 if pd.isna(l7d_avg_km) else l7d_avg_km
        p7d_avg_km = 0 if pd.isna(p7d_avg_km) else p7d_avg_km
        util_change_pct = ((l7d_avg_km - p7d_avg_km) / p7d_avg_km) if p7d_avg_km else None

        l7d_working_days = g.loc[(g["date"] >= l7_start) & (g["date"] <= l7_end) & working_days_mask].shape[0]
        p7d_working_days = g.loc[(g["date"] >= p7_start) & (g["date"] <= p7_end) & working_days_mask].shape[0]

        total_charging_days = charging_mask.sum()
        l7d_charging_days = g.loc[(g["date"] >= l7_start) & (g["date"] <= l7_end) & charging_mask].shape[0]
        p7d_charging_days = g.loc[(g["date"] >= p7_start) & (g["date"] <= p7_end) & charging_mask].shape[0]

        successful = g["successful_charges"].sum()
        partial = g["partial_charges"].sum()
        unsuccessful = g["unsuccessful_charges"].sum()
        total_charges_sum = g["total_charges"].sum() if "total_charges" in g else (successful + partial + unsuccessful)
        fail_rate = (unsuccessful / total_charges_sum) if total_charges_sum else 0

        unpaid_amount_sum = g["unpaid_amount"].sum()
        unpaid_sessions_sum = g["unpaid_sessions"].sum()

        avg_km_working_days = g.loc[working_days_mask, "kms_travelled"].mean()
        avg_km_working_days = 0 if pd.isna(avg_km_working_days) else avg_km_working_days
        avg_ride_hours_working_days = g.loc[working_days_mask, "ride_hours"].mean()
        avg_ride_hours_working_days = 0 if pd.isna(avg_ride_hours_working_days) else avg_ride_hours_working_days

        est_daily_earning = avg_km_working_days * cfg.EARNING_RATE_PER_KM
        # NOTE: Monthly estimate uses the ACTUAL count of working days observed,
        # per the explicit instruction in "Scoring Methodology" sheet ("Do NOT
        # multiply by 26 calendar days... use actual work days in observation
        # period"). The original sheet approximated this as daily*30*WD%, which
        # only equals the true value when the observation window is exactly 30
        # days -- using working_days directly is the documented-correct version.
        est_total_earning = est_daily_earning * working_days

        avg_ride_hours_per_day = g["ride_hours"].mean()
        avg_ride_hours_per_day = 0 if pd.isna(avg_ride_hours_per_day) else avg_ride_hours_per_day
        avg_soc_start = g["soc_ride_start"].mean()
        avg_soc_end = g["soc_ride_end"].mean()
        avg_range = g["range"].mean()
        avg_range = 0 if pd.isna(avg_range) else avg_range

        uptime_mask = g["uptime_pct"] > 0
        avg_uptime = g.loc[uptime_mask, "uptime_pct"].mean()
        avg_uptime = 0 if pd.isna(avg_uptime) else avg_uptime

        last_day_overall = g["date"].max()
        last_working_day = g.loc[working_days_mask, "date"].max()
        current_inactivity_streak = (last_day_overall - last_working_day).days if pd.notna(last_working_day) else total_days

        last_charge_day = g.loc[charging_mask, "date"].max()
        days_since_last_charge = (last_day_overall - last_charge_day).days if pd.notna(last_charge_day) else 999

        metrics = dict(
            vehicle_id=vehicle_id,
            total_days=total_days,
            working_days=working_days,
            work_day_pct=work_day_pct,
            total_kms=total_kms,
            l7d_avg_km=l7d_avg_km,
            p7d_avg_km=p7d_avg_km,
            util_change_pct=util_change_pct,
            l7d_working_days=l7d_working_days,
            p7d_working_days=p7d_working_days,
            total_charging_days=total_charging_days,
            l7d_charging_days=l7d_charging_days,
            p7d_charging_days=p7d_charging_days,
            successful_charges_sum=successful,
            partial_charges_sum=partial,
            unsuccessful_charges_sum=unsuccessful,
            total_charges_sum=total_charges_sum,
            charge_fail_rate_pct=fail_rate,
            unpaid_amount_sum=unpaid_amount_sum,
            unpaid_sessions_sum=unpaid_sessions_sum,
            avg_km_working_days=avg_km_working_days,
            avg_ride_hours_working_days=avg_ride_hours_working_days,
            est_daily_earning=est_daily_earning,
            est_total_earning=est_total_earning,
            avg_ride_hours_per_day=avg_ride_hours_per_day,
            avg_soc_ride_start=avg_soc_start,
            avg_soc_ride_end=avg_soc_end,
            avg_range=avg_range,
            avg_uptime_pct=avg_uptime,
            current_inactivity_streak=current_inactivity_streak,
            days_since_last_charge=days_since_last_charge,
        )
        rows.append(metrics)

    summary = pd.DataFrame(rows)

    # --- apply flags ---
    for flag_name, flag_fn, arg_cols in flag_defs.FLAG_DEFINITIONS:
        summary[flag_name] = summary.apply(lambda r: flag_fn(*[r[c] for c in arg_cols]), axis=1)

    flag_cols = [name for name, _, _ in flag_defs.FLAG_DEFINITIONS]
    summary["risk_score"] = (summary[flag_cols] == "Yes").sum(axis=1)
    summary["risk_level"] = summary["risk_score"].apply(
        lambda n: "High" if n >= cfg.RISK_HIGH else ("Medium" if n >= cfg.RISK_MEDIUM else "Low")
    )
    summary["ews_score"] = (cfg.TOTAL_FLAGS - summary["risk_score"]) / cfg.TOTAL_FLAGS * cfg.COMPOSITE_MAX_EWS

    return summary
