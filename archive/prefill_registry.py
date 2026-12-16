import pandas as pd, config as C

rr = pd.read_csv(C.REPORT_REGISTRY_CSV, dtype=str).fillna("")

def first(s):
    return s.split(";")[0].strip() if s else ""

def fill(col, values):
    blank = rr[col] == ""
    rr.loc[blank, col] = values[blank]

fill("mine_name_confirmed", rr.mine_name_hint.str.strip())
fill("ibm_mine_code_confirmed", rr.ibm_code_candidates.map(first))
fill("reporting_year_confirmed", rr.year_candidates.map(first))

# mark rows that still need your eyes
rr.loc[rr.classification_status == "", "classification_status"] = "PREFILLED_CHECK"
rr.to_csv(C.REPORT_REGISTRY_CSV, index=False)

print("name filled:", (rr.mine_name_confirmed != "").sum(), "of", len(rr))
print("code filled:", (rr.ibm_mine_code_confirmed != "").sum())
print("year filled:", (rr.reporting_year_confirmed != "").sum())
