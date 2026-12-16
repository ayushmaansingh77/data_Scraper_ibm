import re
import pandas as pd
import config as C

rr = pd.read_csv(C.REPORT_REGISTRY_CSV, dtype=str).fillna("")
tri = pd.read_csv("data/pdf_triage.csv", dtype=str).fillna("").drop_duplicates("filename").set_index("filename")

# 1) name from the heading found inside the PDF (if the triage step captured one)
if "mine_name_heading" in tri.columns:
    head = rr.filename.map(tri["mine_name_heading"]).fillna("").str.strip()
    blank = rr.mine_name_confirmed == ""
    rr.loc[blank, "mine_name_confirmed"] = head[blank]
    rr.loc[blank & (head != ""), "classification_status"] = "NAME_FROM_PDF_HEADING"

# 2) fallback: name slug from the filename, e.g. 2022-23_ranchi_p1_balaji_a255e9.pdf -> "balaji"
def slug(fn):
    m = re.match(r"^\d{4}-\d{2}_([a-z]+)_p\d+_(.+)_[0-9a-f]{6}\.pdf$", fn, re.I)
    if not m: return "", ""
    return m.group(1), m.group(2).replace("_", " ").strip().title()

parsed = rr.filename.map(slug)
rr["ibm_region_office"] = parsed.map(lambda t: t[0].title())
slug_name = parsed.map(lambda t: t[1])
blank = rr.mine_name_confirmed == ""
rr.loc[blank, "mine_name_confirmed"] = slug_name[blank]
rr.loc[blank & (slug_name != ""), "classification_status"] = "NAME_FROM_FILENAME_CHECK"

rr.to_csv(C.REPORT_REGISTRY_CSV, index=False)

print("with name now:", (rr.mine_name_confirmed != "").sum(), "of", len(rr))
print("still no name AND no code:", ((rr.mine_name_confirmed == "") & (rr.ibm_mine_code_confirmed == "")).sum())
print(rr.classification_status.value_counts().to_string())
print("\nIBM codes shared by several reports (probably same mine, different years):")
vc = rr[rr.ibm_mine_code_confirmed != ""].ibm_mine_code_confirmed.value_counts()
print((vc > 1).sum(), "codes appear in more than one report; most frequent:")
print(vc.head(5).to_string())
print("\nSample rows:")
print(rr[["report_id", "mine_name_confirmed", "ibm_mine_code_confirmed", "reporting_year_confirmed", "classification_status"]].sample(10, random_state=1).to_string())
