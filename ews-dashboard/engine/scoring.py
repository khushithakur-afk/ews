"""
Battery & Asset score, Earning Proxy score, Credit score, Composite score,
and the TVR stated-vs-observed comparison.

Ports "Scoring Methodology" + "Credit Score Breakdown" sheets.
"""
import pandas as pd
import config as cfg


def _score_at_least(value, thresholds):
    """thresholds: list of (min_value, score), checked highest-first. Returns score for the first match."""
    if value is None or pd.isna(value):
        return 0
    for min_value, score in thresholds:
        if value >= min_value:
            return score
    return 0


def _score_at_most(value, thresholds):
    """thresholds: list of (max_value, score), checked lowest-first. Returns score for the first match."""
    if value is None or pd.isna(value):
        return 0
    for max_value, score in thresholds:
        if value <= max_value:
            return score
    return 0


# ---------------------------------------------------------------------------
# Battery & Asset score (0-20)
# ---------------------------------------------------------------------------
def battery_asset_score(avg_soc_ride_start, avg_uptime_pct, avg_range):
    s_soc = _score_at_least(avg_soc_ride_start, cfg.SOC_THRESHOLDS)
    s_uptime = _score_at_least(avg_uptime_pct, cfg.UPTIME_THRESHOLDS)
    s_range = _score_at_least(avg_range, cfg.RANGE_THRESHOLDS)
    return (s_soc + s_uptime + s_range) / 12 * cfg.COMPOSITE_MAX_BATTERY


# ---------------------------------------------------------------------------
# Earning Proxy score (0-20)
# ---------------------------------------------------------------------------
def earning_proxy_score(avg_km_working_days, est_daily_earning, days_since_last_charge):
    s_akm = _score_at_least(avg_km_working_days, cfg.AKM_THRESHOLDS)
    s_earn = _score_at_least(est_daily_earning, cfg.DAILY_EARN_THRESHOLDS)
    s_inact = _score_at_most(days_since_last_charge, cfg.DAYS_SINCE_CHARGE_SCORE)
    return (s_akm + s_earn + s_inact) / 12 * cfg.COMPOSITE_MAX_EARNING


# ---------------------------------------------------------------------------
# Credit score (0-20 contribution to composite; 0-100 standalone)
# ---------------------------------------------------------------------------
def credit_score(master_row: dict):
    """
    master_row: dict-like with the credit input fields (see config.COLUMNS).
    Returns (credit_score_0_100, credit_pts_0_20) or (None, None) if no credit
    data is present for this vehicle at all.

    Only the Banking/CIBIL Bucket (CB) is used; Vehicle Bucket (VB) and
    Demographic Bucket (DB) are excluded.
    """
    required_any = ["cibil_score", "enquiries_6m", "dpd_history", "emi_coverage_ratio"]
    if all(pd.isna(master_row.get(k)) or master_row.get(k) in (None, "") for k in required_any):
        return None, None

    # Banking / CIBIL Bucket (CB) only — max raw score = 20, normalised to 0-100
    cibil_raw = master_row.get("cibil_score")
    if isinstance(cibil_raw, str) and cibil_raw.strip().upper() == "NTC":
        s_bur = cfg.CIBIL_NTC_SCORE
    else:
        s_bur = _score_at_least(pd.to_numeric(cibil_raw, errors="coerce"), cfg.CIBIL_THRESHOLDS)
    s_enq = _score_at_most(master_row.get("enquiries_6m"), cfg.ENQUIRIES_THRESHOLDS)
    dpd_raw = str(master_row.get("dpd_history", "none")).strip().lower()
    s_dpd = cfg.DPD_SCORES.get(dpd_raw, cfg.DPD_SCORES["none"])
    s_semi = _score_at_least(master_row.get("emi_coverage_ratio"), cfg.EMI_COVERAGE_THRESHOLDS)
    cb = (s_bur + s_enq + s_dpd + s_semi) / 16

    score_100 = cb * 100
    pts_20 = score_100 / 100 * cfg.COMPOSITE_MAX_CREDIT
    return round(score_100, 1), round(pts_20, 2)


# ---------------------------------------------------------------------------
# Composite score + Rating
# ---------------------------------------------------------------------------
def composite_rating(composite_score):
    for min_score, label in cfg.RATING_BANDS:
        if composite_score >= min_score:
            return label
    return cfg.RATING_BANDS[-1][1]


def build_scorecard(vehicle_summary: pd.DataFrame, master: pd.DataFrame) -> pd.DataFrame:
    """
    Combines telematics-derived EWS score with Battery/Earning/Credit scores
    into the Portfolio Scorecard view.
    """
    df = vehicle_summary.merge(master, on="vehicle_id", how="left")

    df["battery_score"] = df.apply(
        lambda r: battery_asset_score(r["avg_soc_ride_start"], r["avg_uptime_pct"], r["avg_range"]), axis=1
    )
    df["earning_score"] = df.apply(
        lambda r: earning_proxy_score(r["avg_km_working_days"], r["est_daily_earning"], r["days_since_last_charge"]),
        axis=1,
    )

    credit_results = df.apply(lambda r: credit_score(r.to_dict()), axis=1)
    df["credit_score_100"] = credit_results.apply(lambda t: t[0])
    df["credit_pts"] = credit_results.apply(lambda t: t[1])

    df["composite_score"] = (
        df["ews_score"] + df["battery_score"] + df["earning_score"] + df["credit_pts"].fillna(0)
    )
    df["rating"] = df["composite_score"].apply(composite_rating)
    return df


# ---------------------------------------------------------------------------
# TVR Verification (stated vs observed) -- only meaningful where stated data exists
# ---------------------------------------------------------------------------
def build_tvr_comparison(scorecard: pd.DataFrame) -> pd.DataFrame:
    cols_needed = ["tvr_stated_km_per_day", "tvr_stated_daily_income"]
    if not all(c in scorecard.columns for c in cols_needed):
        return pd.DataFrame()

    df = scorecard.copy()
    df["observed_akm"] = df["avg_km_working_days"]
    df["km_variance_pct"] = (df["observed_akm"] - df["tvr_stated_km_per_day"]) / df["tvr_stated_km_per_day"]
    df["observed_daily_income"] = df["observed_akm"] * cfg.EARNING_RATE_PER_KM
    df["earn_variance_pct"] = (
        (df["observed_daily_income"] - df["tvr_stated_daily_income"]) / df["tvr_stated_daily_income"]
    )
    df["wd_pct_observed"] = df["work_day_pct"]

    keep = ["vehicle_id", "customer_name", "tvr_stated_km_per_day", "observed_akm", "km_variance_pct",
            "tvr_stated_daily_income", "observed_daily_income", "earn_variance_pct", "wd_pct_observed"]
    keep = [c for c in keep if c in df.columns]
    return df[keep]
