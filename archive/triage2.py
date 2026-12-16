import pandas as pd
import config as C

g = pd.read_csv(C.GRADE_OBS_CSV, dtype=str).fillna("")
txt = g.source_text.str.replace(r"\s+", " ", regex=True)
unv = g.verification_status == "UNVERIFIED"

keep = txt.str.contains(r"(?i)grade of (?:the )?(?:mineral )?reject|grade of sub[- ]?grade|\b3[eg]\b", regex=True)
bin_list = txt.str.count(r"(?i)\bFe\b") >= 3
price = txt.str.contains(r"(?i)\bRs\.?\s|sale price|sale value|cost of production|ex-mines", regex=True)
proposed_only = txt.str.contains(r"(?i)proposed", regex=True) & ~txt.str.contains(r"(?i)actual", regex=True)

for mask, why in [(bin_list & ~keep, "GRADE_BIN_LIST"), (price, "PRICE_CONTEXT"), (proposed_only & ~keep, "PROPOSED_ONLY")]:
    hit = unv & mask & (g.verification_status == "UNVERIFIED")
    g.loc[hit, "review_flag"] = g.loc[hit, "review_flag"] + ";" + why
    g.loc[hit, "verification_status"] = "NOT_OBSERVATION"
    print(why, int(hit.sum()))

g.to_csv(C.GRADE_OBS_CSV, index=False)
print(g.verification_status.value_counts().to_string())
