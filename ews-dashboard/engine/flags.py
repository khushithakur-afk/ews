"""
F1-F11 behavioral flags, computed per vehicle.

Each function takes the per-vehicle summary metrics already computed in
aggregator.py and returns "Yes"/"No". Kept separate from aggregator.py so
each flag's logic can be read, tested, and tweaked in isolation.
"""
import config as cfg


def f1_sharp_util_drop(util_change_pct):
    if util_change_pct is None:
        return "No"
    return "Yes" if util_change_pct <= cfg.SHARP_UTIL_DROP_PCT else "No"


def f2_mild_util_drop(util_change_pct):
    if util_change_pct is None:
        return "No"
    return "Yes" if cfg.MILD_UTIL_DROP_LOW < util_change_pct <= cfg.MILD_UTIL_DROP_HIGH else "No"


def f3_reduced_active_driving_days(l7d_working_days, p7d_working_days):
    return "Yes" if l7d_working_days < p7d_working_days else "No"


def f4_low_work_day_pct(work_day_pct):
    return "Yes" if work_day_pct < cfg.LOW_WORK_DAY_PCT else "No"


def f5_idle_3_7_days(current_inactivity_streak):
    return "Yes" if cfg.INACTIVITY_SHORT_MIN <= current_inactivity_streak <= cfg.INACTIVITY_SHORT_MAX else "No"


def f6_idle_over_7_days(current_inactivity_streak):
    return "Yes" if current_inactivity_streak > cfg.INACTIVITY_LONG else "No"


def f7_reduced_charging_freq(l7d_charging_days, p7d_charging_days):
    return "Yes" if l7d_charging_days < p7d_charging_days else "No"


def f8_no_charge_5plus_days(days_since_last_charge):
    return "Yes" if days_since_last_charge >= cfg.NO_CHARGE_DAYS else "No"


def f9_fail_rate_over_20pct(unsuccessful_charges, total_charges):
    if not total_charges:
        return "No"
    return "Yes" if (unsuccessful_charges / total_charges) > cfg.CHARGE_FAIL_RATE_PCT else "No"


def f10_unpaid_dues(unpaid_amount):
    return "Yes" if unpaid_amount > 0 else "No"


def f11_low_uptime(avg_uptime_pct):
    return "Yes" if avg_uptime_pct < cfg.LOW_UPTIME_PCT else "No"


# Ordered list used by aggregator.py to build the flag columns + risk score
FLAG_DEFINITIONS = [
    ("F1_sharp_util_drop", f1_sharp_util_drop, ["util_change_pct"]),
    ("F2_mild_util_drop", f2_mild_util_drop, ["util_change_pct"]),
    ("F3_reduced_active_driving_days", f3_reduced_active_driving_days, ["l7d_working_days", "p7d_working_days"]),
    ("F4_low_work_day_pct", f4_low_work_day_pct, ["work_day_pct"]),
    ("F5_idle_3_7_days", f5_idle_3_7_days, ["current_inactivity_streak"]),
    ("F6_idle_over_7_days", f6_idle_over_7_days, ["current_inactivity_streak"]),
    ("F7_reduced_charging_freq", f7_reduced_charging_freq, ["l7d_charging_days", "p7d_charging_days"]),
    ("F8_no_charge_5plus_days", f8_no_charge_5plus_days, ["days_since_last_charge"]),
    ("F9_fail_rate_over_20pct", f9_fail_rate_over_20pct, ["unsuccessful_charges_sum", "total_charges_sum"]),
    ("F10_unpaid_dues", f10_unpaid_dues, ["unpaid_amount_sum"]),
    ("F11_low_uptime", f11_low_uptime, ["avg_uptime_pct"]),
]
