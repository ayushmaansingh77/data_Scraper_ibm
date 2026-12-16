import pandas as pd, config as C

g = pd.read_csv(C.GRADE_OBS_CSV, dtype=str).fillna("")
unv = g.verification_status == "UNVERIFIED"
key = g.report_id + "|" + g.source_page + "|" + g.grade_original.str.lower().str.replace(r"\s+", "", regex=True)
g.loc[unv & key.duplicated(keep="first"), "verification_status"] = "DUPLICATE"
unv = g.verification_status == "UNVERIFIED"
g.loc[unv & g.review_flag.str.contains("out_of_range"), "verification_status"] = "REJECTED"
g.to_csv(C.GRADE_OBS_CSV, index=False)
print(g.verification_status.value_counts())
