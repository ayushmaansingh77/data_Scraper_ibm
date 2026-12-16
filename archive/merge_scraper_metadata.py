import re, shutil
import pandas as pd
import config as C

shutil.copy(C.REPORT_REGISTRY_CSV, C.PROCESSED / "report_registry_backup.csv")
rr = pd.read_csv(C.REPORT_REGISTRY_CSV, dtype=str).fillna("")
tri = pd.read_csv("data/pdf_triage.csv", dtype=str).fillna("").drop_duplicates("filename").set_index("filename")
CODE = re.compile(r"\b\d{2}[A-Z]{3}\d{5}\b")

def pull(col):
    if col not in tri.columns:
        return pd.Series("", index=rr.index)
    return rr.filename.map(tri[col]).fillna("").astype(str).str.strip()

rr["mine_name_confirmed"] = pull("mine_name_raw")
rr["state"] = pull("state").str.title()
rr["district"] = pull("district").str.title()
rr["reporting_year_confirmed"] = rr.filename.str.extract(r"^(\d{4}-\d{2})")[0].fillna("")

def single_code(s):
    codes = set(CODE.findall(s))
    return codes.pop() if len(codes) == 1 else ""

rr["ibm_mine_code_confirmed"] = pull("mine_codes_found").map(single_code)

# extra info columns for later checking
for col in ["owner", "inspection_date", "iron_ore_candidate", "is_draft", "needs_review"]:
    rr[col] = pull(col)

rr["classification_status"] = "FROM_TRACKER"
rr.to_csv(C.REPORT_REGISTRY_CSV, index=False)

print("reports:", len(rr))
print("with name:", (rr.mine_name_confirmed != "").sum())
print("with state:", (rr.state != "").sum())
print("with year:", (rr.reporting_year_confirmed != "").sum())
print("with a single IBM code:", (rr.ibm_mine_code_confirmed != "").sum())
print("no name AND no code (cannot become a mine):", ((rr.mine_name_confirmed == "") & (rr.ibm_mine_code_confirmed == "")).sum())
print(rr[["report_id", "mine_name_confirmed", "state", "district", "reporting_year_confirmed", "ibm_mine_code_confirmed"]].head(8).to_string())
