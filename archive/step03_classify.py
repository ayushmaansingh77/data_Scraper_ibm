import re, json
import pandas as pd
import config as C

CODE = re.compile(r"\b\d{2}[A-Z]{3}\d{5}\b")
FY   = re.compile(r"\b(20\d{2})\s*[-\u2013/]\s*(\d{2}|20\d{2})\b")
NAME = re.compile(r"name\s+of\s+(?:the\s+)?mine\s*[:\-]?\s*([^\n]{3,80})", re.I)
MANUAL = ["mine_name_confirmed", "reporting_year_confirmed", "ibm_mine_code_confirmed",
          "state", "district", "classification_status"]

def top(xs, k=5):
    return ";".join(pd.Series(xs).value_counts().head(k).index) if xs else ""

rows = []
for r in pd.read_csv(C.IDS_CSV).itertuples():
    f = C.TEXT_DIR / f"{r.report_id}.json"
    if not f.exists(): continue
    d = json.loads(f.read_text(encoding="utf-8"))
    full = "\n".join(p["text"] for p in d["pages"]); low = full.lower()
    names = NAME.findall(full)
    iron = sum(low.count(k) for k in ("iron ore", "hematite", "magnetite", "% fe", "fe grade"))
    rows.append({"report_id": r.report_id, "filename": r.filename,
                 "ibm_code_candidates": top(CODE.findall(full)),
                 "year_candidates": top([f"{a}-{b[-2:]}" for a, b in FY.findall(full)]),
                 "mine_name_hint": names[0].strip() if names else "",
                 "iron_ore_score": iron, "is_mcdr_candidate": "mcdr" in low or "mineral conservation and development" in low})
new = pd.DataFrame(rows)
for c in MANUAL: new[c] = ""
if C.REPORT_REGISTRY_CSV.exists():            # keep what you've already filled in
    old = pd.read_csv(C.REPORT_REGISTRY_CSV, dtype=str).fillna("")
    keep = old[["report_id"] + [c for c in MANUAL + ["mine_id"] if c in old]]
    new = new.drop(columns=MANUAL).merge(keep, on="report_id", how="left").fillna("")
new.to_csv(C.REPORT_REGISTRY_CSV, index=False)
print(len(new), "reports ->", C.REPORT_REGISTRY_CSV)
