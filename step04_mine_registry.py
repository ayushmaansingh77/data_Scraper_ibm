import re
import pandas as pd
import config as C

def norm(s):
    s = re.sub(r"\b(iron|ore|mine|mines|project|limited|ltd|pvt|private)\b", "", s.lower())
    return re.sub(r"[^a-z0-9]+", " ", s).strip()

rr = pd.read_csv(C.REPORT_REGISTRY_CSV, dtype=str).fillna("")
cols = ["mine_id", "mine_name", "ibm_mine_code", "state", "district", "latitude", "longitude", "match_basis", "needs_review"]
mines = pd.read_csv(C.MINE_REGISTRY2_CSV, dtype=str).fillna("").to_dict("records") if C.MINE_REGISTRY2_CSV.exists() else []
by_code = {m["ibm_mine_code"]: m for m in mines if m["ibm_mine_code"]}
by_name = {norm(m["mine_name"]): m for m in mines if m["mine_name"]}
ids = []
for r in rr.itertuples():
    code, name = r.ibm_mine_code_confirmed.strip(), r.mine_name_confirmed.strip()
    if not code and not name: ids.append(""); continue
    m = by_code.get(code) if code else None
    if m is None and name and not code: m = by_name.get(norm(name))
    if m is None:
        used_nums = [int(x["mine_id"][1:]) for x in mines if x["mine_id"].startswith("M") and x["mine_id"][1:].isdigit()]
        next_num = (max(used_nums) + 1) if used_nums else 1
        m = {"mine_id": f"M{next_num:04d}", "mine_name": name, "ibm_mine_code": code, "state": r.state,
             "district": r.district, "latitude": "", "longitude": "",
             "match_basis": "ibm_code" if code else "name_only", "needs_review": "NO" if code else "YES"}
        mines.append(m)
        if code: by_code[code] = m
        if name: by_name[norm(name)] = m
    ids.append(m["mine_id"])
rr["mine_id"] = ids
rr.to_csv(C.REPORT_REGISTRY_CSV, index=False)
pd.DataFrame(mines, columns=cols).to_csv(C.MINE_REGISTRY2_CSV, index=False)
print(len(mines), "unique mines | name-only matches to review:", sum(m["needs_review"] == "YES" for m in mines))
