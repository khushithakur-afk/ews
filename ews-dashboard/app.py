"""
EWS MIS Dashboard
Run with: streamlit run app.py
"""
import streamlit as st
import pandas as pd
import config as cfg
from engine.data_loader import load_raw_data, get_master_data
from engine.aggregator import build_vehicle_summary
from engine.scoring import build_scorecard, build_tvr_comparison

st.set_page_config(page_title="EWS MIS Dashboard", layout="wide", page_icon="⚡")

# ---------------------------------------------------------------------------
# Sidebar — data refresh
# ---------------------------------------------------------------------------
st.sidebar.title("⚡ EWS MIS Dashboard")
tele_path = st.sidebar.text_input("Telemetry CSV path", value=cfg.DAILY_CSV_PATH)
master_path = st.sidebar.text_input("Master CSV path", value=cfg.MASTER_CSV_PATH)
refresh = st.sidebar.button("🔄 Reload data", use_container_width=True)

if "data_loaded" not in st.session_state or refresh:
    try:
        raw_df = load_raw_data(tele_path, master_path)
        st.session_state["raw_df"] = raw_df
        st.session_state["data_loaded"] = True
        st.session_state["load_error"] = None
    except Exception as e:
        st.session_state["load_error"] = str(e)
        st.session_state["data_loaded"] = False

if st.session_state.get("load_error"):
    st.error(f"Couldn't load data:\n\n{st.session_state['load_error']}")
    st.stop()

raw_df = st.session_state["raw_df"]
st.sidebar.success(f"Loaded {len(raw_df):,} rows · {raw_df['reg_no'].nunique()} vehicles")
st.sidebar.caption(f"Data as of: {raw_df['date'].max().date()}")

# ---------------------------------------------------------------------------
# Compute (re-runs fresh every time data is loaded — read-only dashboard)
# ---------------------------------------------------------------------------
summary = build_vehicle_summary(raw_df)
master = get_master_data(raw_df)
scorecard = build_scorecard(summary, master)
tvr = build_tvr_comparison(scorecard)

flag_cols = [c for c in scorecard.columns if c.startswith("F") and "_" in c]

# ---------------------------------------------------------------------------
# Header KPIs
# ---------------------------------------------------------------------------
st.title("Portfolio EWS MIS Dashboard")

k1, k2, k3, k4 = st.columns(4)
k1.metric("Total Vehicles", scorecard["reg_no"].nunique() if "reg_no" in scorecard.columns else scorecard["vehicle_id"].nunique())
k2.metric("High Risk", int((scorecard["risk_level"] == "High").sum()))
k3.metric("Medium Risk", int((scorecard["risk_level"] == "Medium").sum()))
k4.metric("Avg Composite Score", f"{scorecard['composite_score'].mean():.1f}")

st.divider()

tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs(
    ["📊 Portfolio Scorecard", "🚩 EWS Flags", "🔍 Vehicle Detail", "📋 TVR Verification", "📖 Methodology", "👤 Customer Summary"]
)

# ---------------------------------------------------------------------------
# TAB 1 — Portfolio Scorecard
# ---------------------------------------------------------------------------
with tab1:
    st.subheader("Composite Scorecard — all vehicles")

    risk_filter = st.multiselect(
        "Filter by risk level", options=["Low", "Medium", "High"],
        default=["Low", "Medium", "High"], key="risk_filter"
    )
    view = scorecard[scorecard["risk_level"].isin(risk_filter)].copy()

    display_cols = {
        "vehicle_id": "Vehicle ID",
        "customer_name": "Customer",
        "customer_type": "Type",
        "ews_score": "EWS /40",
        "battery_score": "Battery /20",
        "earning_score": "Earning /20",
        "credit_pts": "Credit /20",
        "composite_score": "Composite /100",
        "rating": "Rating",
        "risk_score": "Risk Score /11",
        "risk_level": "Risk Level",
    }
    show_cols = [c for c in display_cols if c in view.columns]
    pretty = view[show_cols].rename(columns=display_cols).round(2)
    pretty = pretty.sort_values("Composite /100", ascending=False)

    st.dataframe(
        pretty,
        use_container_width=True,
        hide_index=True,
        column_config={
            "Composite /100": st.column_config.ProgressColumn(
                "Composite /100", min_value=0, max_value=100, format="%.1f"
            ),
        },
    )

    st.bar_chart(pretty.set_index("Vehicle ID")[["EWS /40", "Battery /20", "Earning /20", "Credit /20"]])

# ---------------------------------------------------------------------------
# TAB 2 — EWS Flags detail
# ---------------------------------------------------------------------------
with tab2:
    st.subheader("Behavioral Flags — F1 to F11")
    flag_view_cols = ["vehicle_id", "customer_name", "risk_score", "risk_level"] + flag_cols
    flag_view_cols = [c for c in flag_view_cols if c in scorecard.columns]
    flags_pretty = scorecard[flag_view_cols].copy()
    flags_pretty.columns = [c.replace("_", " ").title() for c in flags_pretty.columns]
    st.dataframe(flags_pretty, use_container_width=True, hide_index=True)

    st.caption("Flag count per vehicle:")
    flag_counts = scorecard.set_index("vehicle_id")[flag_cols].apply(lambda c: (c == "Yes")).sum(axis=0)
    st.bar_chart(flag_counts.rename(lambda x: x.replace("_", " ")))

# ---------------------------------------------------------------------------
# TAB 3 — Vehicle Detail (drill-down)
# ---------------------------------------------------------------------------
with tab3:
    st.subheader("Single Vehicle Drill-down")
    vehicle_options = scorecard["vehicle_id"].tolist()
    labels = {
        vid: f"{vid} — {scorecard.loc[scorecard['vehicle_id'] == vid, 'customer_name'].values[0]}"
        if "customer_name" in scorecard.columns else vid
        for vid in vehicle_options
    }
    selected = st.selectbox("Select vehicle", vehicle_options, format_func=lambda v: labels.get(v, v))
    row = scorecard[scorecard["vehicle_id"] == selected].iloc[0]

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Composite Score", f"{row['composite_score']:.1f}", row.get("rating"))
    c2.metric("Working Day %", f"{row['work_day_pct']*100:.0f}%")
    c3.metric("Avg Uptime %", f"{row['avg_uptime_pct']:.0f}%")
    c4.metric("Risk Score", f"{row['risk_score']}/11", row["risk_level"])

    st.markdown("**Utilisation**")
    u1, u2, u3 = st.columns(3)
    u1.metric("Last 7D Avg KM/Day", f"{row['l7d_avg_km']:.1f}")
    u2.metric("Prev 7D Avg KM/Day", f"{row['p7d_avg_km']:.1f}")
    u3.metric("Util Change %", f"{row['util_change_pct']*100:.1f}%" if pd.notna(row["util_change_pct"]) else "NA")

    st.markdown("**Charging**")
    ch1, ch2, ch3 = st.columns(3)
    ch1.metric("Charging Days", int(row["total_charging_days"]))
    ch2.metric("Fail Rate %", f"{row['charge_fail_rate_pct']*100:.1f}%")
    ch3.metric("Days Since Last Charge", int(row["days_since_last_charge"]))

    st.markdown("**Earning Proxy**")
    e1, e2 = st.columns(2)
    e1.metric("Est. Daily Earning (₹)", f"₹{row['est_daily_earning']:.0f}")
    e2.metric("Est. Total Earning (₹)", f"₹{row['est_total_earning']:.0f}")

    vehicle_history = raw_df[raw_df["vehicle_id"] == selected].sort_values("date")
    st.markdown("**Daily KMs Travelled (full history)**")
    st.line_chart(vehicle_history.set_index("date")["kms_travelled"])

# ---------------------------------------------------------------------------
# TAB 4 — TVR Verification
# ---------------------------------------------------------------------------
with tab4:
    st.subheader("TVR Verification — Stated vs Observed")
    if tvr.empty:
        st.info(
            "No TVR 'stated' data found in the CSV (tvr_stated_km_per_day / "
            "tvr_stated_daily_income columns). Add them to see this comparison."
        )
    else:
        tvr_pretty = tvr.rename(columns={
            "vehicle_id": "Vehicle ID", "customer_name": "Customer",
            "tvr_stated_km_per_day": "Stated KM/Day", "observed_akm": "Observed AKM",
            "km_variance_pct": "KM Variance %", "tvr_stated_daily_income": "Stated Daily ₹",
            "observed_daily_income": "Observed Daily ₹", "earn_variance_pct": "Earn Variance %",
            "wd_pct_observed": "WD% Observed",
        })
        st.dataframe(tvr_pretty.round(2), use_container_width=True, hide_index=True)

# ---------------------------------------------------------------------------
# TAB 5 — Methodology reference
# ---------------------------------------------------------------------------
with tab5:
    st.subheader("Scoring Methodology")
    st.markdown("""
**Composite Score (0–100)** = EWS pts (40) + Battery pts (20) + Earning pts (20) + Credit pts (20)

| Bucket | Max | Basis |
|---|---|---|
| EWS Contribution | 40 | (11 − active flags) ÷ 11 × 40 |
| Battery & Asset | 20 | (SOC score + Uptime score + Range score) ÷ 12 × 20 |
| Earning Proxy | 20 | (AKM score + Daily-earn score + Inactivity score) ÷ 12 × 20 |
| Credit Score | 20 | Credit Score(/100) ÷ 100 × 20 |
""")

    st.subheader("Behavioral Flags (F1–F11)")
    flag_matrix = pd.DataFrame([
        ["F1", "Sharp Util Drop", "Utilisation", "Util Change % ≤ −30%"],
        ["F2", "Mild Util Drop", "Utilisation", "Util Change % between −30% and −10%"],
        ["F3", "Reduced Active Driving Days", "Utilisation", "L7D working days < P7D working days"],
        ["F4", "Low Work Day %", "Utilisation", "Working Day % < 50%"],
        ["F5", "Idle 3–7 Days", "Inactivity", "Current inactivity streak 3–7 days"],
        ["F6", "Idle >7 Days", "Inactivity", "Current inactivity streak > 7 days"],
        ["F7", "Reduced Charging Freq", "Charging", "L7D charging days < P7D charging days"],
        ["F8", "No Charge ≥5 Days", "Charging", "Days since last charge ≥ 5"],
        ["F9", "Fail Rate >20%", "Charging", "Unsuccessful ÷ total charges > 20%"],
        ["F10", "Unpaid Dues", "Financial", "Unpaid amount (post-tax) > 0"],
        ["F11", "Low Uptime", "Asset", "Avg uptime % < 85%"],
    ], columns=["Flag", "Name", "Category", "Trigger Condition"])
    st.dataframe(flag_matrix, use_container_width=True, hide_index=True)

    st.subheader("Credit Score (CB only, 0–100, scaled to 20 pts in composite)")
    st.markdown("""
| Bucket | Sub-metrics | Max Raw | Formula |
|---|---|---|---|
| Banking / CIBIL (CB) | CIBIL, Enquiries, DPD, EMI Coverage | 16 | (s_bur+s_enq+s_dpd+s_semi) ÷ 16 × 100 |

*Vehicle Bucket (VB) and Demographic Bucket (DB) are excluded from scoring.*
""")

# ---------------------------------------------------------------------------
# TAB 6 — Customer Summary
# ---------------------------------------------------------------------------
with tab6:
    st.subheader("Customer Summary")

    cs = scorecard.copy()
    cs["avg_km_from_delivery"] = (cs["total_kms"] / cs["total_days"]).round(2)
    cs["work_day_pct_display"] = (cs["work_day_pct"] * 100).round(1)
    cs["monthly_earnings"] = (cs["work_day_pct"] * cs["est_daily_earning"] * 30).round(0)
    cs["FOIR"] = (cs["EMI"] / cs["monthly_earnings"]).where(cs["monthly_earnings"] > 0).round(3)

    col_map = {
        "customer_name":        "Customer Name",
        "vehicle_id":           "Reg No.",
        "customer_type":        "Type",
        "composite_score":      "Composite Score",
        "rating":               "Rating",
        "total_days":           "Days Since Delivery",
        "working_days":         "Working Days (>30 km)",
        "work_day_pct_display": "Work Day %",
        "total_kms":            "Total KMs Driven",
        "avg_km_working_days":  "Avg KMs (Working Days)",
        "avg_km_from_delivery": "Avg KMs From Del. Date",
        "est_daily_earning":    "Daily Est. Earnings (₹)",
        "monthly_earnings":     "Monthly Est. Earnings (₹)",
        "EMI":                  "EMI (₹)",
        "FOIR":                 "FOIR",
    }
    show = [c for c in col_map if c in cs.columns]
    out = cs[show].rename(columns=col_map)
    out["Total KMs Driven"] = out["Total KMs Driven"].round(1)
    out["Avg KMs (Working Days)"] = out["Avg KMs (Working Days)"].round(1)
    out["Daily Est. Earnings (₹)"] = out["Daily Est. Earnings (₹)"].round(0)

    st.dataframe(out, use_container_width=True, hide_index=True)
