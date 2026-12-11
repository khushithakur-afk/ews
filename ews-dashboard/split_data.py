import pandas as pd, os

base = os.path.join(os.path.dirname(__file__), "data")
master_only_cols = [
    "customer_type", "cibil_score", "enquiries_6m",
    "dpd_history", "emi_coverage_ratio", "tvr_stated_km_per_day", "tvr_stated_daily_income",
]
drop_cols = [
    "vehicle_age_years", "residence_type", "residence_vintage_years",
    "applicant_age", "dl_experience_years",
]

for src, tele_out, master_out in [
    ("raw_data.csv",        "telemetry.csv",        "master.csv"),
    ("raw_data_sample.csv", "telemetry_sample.csv", "master_sample.csv"),
]:
    df = pd.read_csv(os.path.join(base, src))
    tele = df.drop(columns=master_only_cols + drop_cols).rename(columns={
        "reg_no": "vehicle_registration_no",
        "customer_name": "org_name",
    })
    # Fix column order: vehicle_registration_no 2nd, org_name 3rd
    other_cols = [c for c in tele.columns if c not in ("vehicle_registration_no", "org_name")]
    tele = tele[[other_cols[0], "vehicle_registration_no", "org_name"] + other_cols[1:]]
    tele.to_csv(os.path.join(base, tele_out), index=False)

    master_cols = ["reg_no", "customer_name"] + master_only_cols
    master = (df[master_cols]
              .sort_values("reg_no")
              .drop_duplicates(subset=["reg_no", "customer_name"], keep="last")
              .reset_index(drop=True))
    master.to_csv(os.path.join(base, master_out), index=False)
    print(f"{src} -> telemetry: {len(tele)}r x {len(tele.columns)}c | master: {len(master)}r x {len(master.columns)}c")