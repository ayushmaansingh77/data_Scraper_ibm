import re, subprocess, sys
import pandas as pd
import config as C

CODE = re.compile(r"\b(\d{2}[A-Z]{3}\d{5})\b", re.I)

rr = pd.read_csv(C.REPORT_REGISTRY_CSV, dtype=str).fillna("")
extracted_codes = 0
for i, r in rr.iterrows():
    nm = r["mine_name_confirmed"].strip()
    m = CODE.search(nm)
    if m:
        code = m.group(1).upper()
        if not r["ibm_mine_code_confirmed"].strip():
            rr.at[i, "ibm_mine_code_confirmed"] = code
            extracted_codes += 1
        cleaned = re.sub(r"\s+", " ", CODE.sub("", nm)).strip(" -_")
        rr.at[i, "mine_name_confirmed"] = cleaned

# Normalize known stem alias (e.g., Barsuan -> Barsua) for name-only rows when coded Barsua exists
rr.loc[rr["mine_name_confirmed"].str.strip().str.lower() == "barsuan", "mine_name_confirmed"] = "Barsua"

# Match name-only rows to coded mines if normalized stem matches uniquely
def norm_stem(s):
    s = re.sub(r"\b(iron|ore|mine|mines|block|project|limited|ltd|pvt|private|ml|no|\d+)\b", "", s.lower())
    return re.sub(r"[^a-z]+", " ", s).strip()

coded = rr[rr["ibm_mine_code_confirmed"].str.strip() != ""]
stem_to_codes = coded.groupby(coded["mine_name_confirmed"].map(norm_stem))["ibm_mine_code_confirmed"].unique()
stem_matched = 0
for i, r in rr.iterrows():
    if r["ibm_mine_code_confirmed"].strip():
        continue
    st = norm_stem(r["mine_name_confirmed"])
    if st and st in stem_to_codes and len(stem_to_codes[st]) == 1:
        rr.at[i, "ibm_mine_code_confirmed"] = stem_to_codes[st][0]
        stem_matched += 1

rr["mine_id"] = ""
rr.to_csv(C.REPORT_REGISTRY_CSV, index=False)
if C.MINE_REGISTRY2_CSV.exists():
    C.MINE_REGISTRY2_CSV.unlink()

subprocess.run([sys.executable, "step04_mine_registry.py"], check=True)
print(f"Embedded codes extracted from names: {extracted_codes} | stem-matched to unique coded mines: {stem_matched}")
