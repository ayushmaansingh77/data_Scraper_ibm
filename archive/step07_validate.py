import pandas as pd
import config as C

REQ = ["mine_id", "reporting_year", "material_type", "grade_basis", "observation_type", "source_pdf", "source_page", "report_id"]
df = pd.read_csv(C.GRADE_OBS_CSV, dtype=str).fillna("")
sel = df[(df.verification_status.str.upper() == "VERIFIED") & (df.modelling_eligibility.str.upper() == "YES")]
keep, bad = [], []
for _, r in sel.iterrows():
    errs = [f"missing_{c}" for c in REQ if not r[c].strip()]
    try:
        lo = float(r.grade_min or r.grade_value); hi = float(r.grade_max or r.grade_value)
        if not (0 <= lo <= hi <= 100): errs.append("bad_grade_range")
    except ValueError:
        errs.append("grade_not_numeric")
    if r.observation_type.lower() == "proposed": errs.append("proposed_not_ground_truth")
    (bad if errs else keep).append({**r.to_dict(), "errors": ";".join(errs)})
pd.DataFrame(keep).drop(columns="errors", errors="ignore").to_csv(C.VERIFIED_CSV, index=False)
pd.DataFrame(bad).to_csv(C.PROCESSED / "validation_failures.csv", index=False)
print(len(keep), "verified rows from", len({k['mine_id'] for k in keep}), "mines |", len(bad), "failed")
