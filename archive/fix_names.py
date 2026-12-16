import re
import pandas as pd
import config as C

rr = pd.read_csv(C.REPORT_REGISTRY_CSV, dtype=str).fillna("")

# 1) remove the boolean junk
junk = rr.mine_name_confirmed.str.strip().str.lower().isin(["false", "true", "nan", "none"])
print("junk names cleared:", junk.sum())
rr.loc[junk, "mine_name_confirmed"] = ""

# 2) name from filename: 2022-23_ranchi_p1_balaji_a255e9.pdf -> "Balaji"
def slug_name(fn):
    m = re.match(r"^\d{4}-\d{2}_[a-z]+_p\d+_(.+?)_*[0-9a-f]{6}\.pdf$", fn, re.I)
    return m.group(1).replace("_", " ").strip().title() if m else ""

nm = rr.filename.map(slug_name)
blank = rr.mine_name_confirmed == ""
rr.loc[blank, "mine_name_confirmed"] = nm[blank]
rr.loc[blank & (nm != ""), "classification_status"] = "NAME_FROM_FILENAME_CHECK"
rr.loc[blank & (nm == ""), "classification_status"] = "NO_NAME_FOUND"

rr.to_csv(C.REPORT_REGISTRY_CSV, index=False)
print("with name:", (rr.mine_name_confirmed != "").sum(), "of", len(rr))
print("no name and no code:", ((rr.mine_name_confirmed == "") & (rr.ibm_mine_code_confirmed == "")).sum())
print(rr.classification_status.value_counts().to_string())
print()
print(rr[["report_id", "filename", "mine_name_confirmed", "ibm_mine_code_confirmed", "reporting_year_confirmed"]]
      .sample(12, random_state=2).to_string(max_colwidth=45))
