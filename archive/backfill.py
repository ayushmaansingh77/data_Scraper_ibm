import pandas as pd, config as C

g = pd.read_csv(C.GRADE_OBS_CSV, dtype=str).fillna("")
rr = pd.read_csv(C.REPORT_REGISTRY_CSV, dtype=str).fillna("").set_index("report_id")

for col, src in [("mine_id", "mine_id"), ("reporting_year", "reporting_year_confirmed")]:
    fill = g.report_id.map(rr[src]).fillna("")
    g[col] = g[col].where(g[col] != "", fill)

g.to_csv(C.GRADE_OBS_CSV, index=False)
print("rows with mine_id:", (g.mine_id != "").sum(), "of", len(g))
print("reports without mine_id:", sorted(g[g.mine_id == ""].report_id.unique())[:20])
