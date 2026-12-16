import re, json, hashlib
import pandas as pd
import config as C

NUM = r"(\d{1,3}(?:\.\d+)?)"
FE = r"\bFe(?![\w])(?:\s*(?:grade|content|%|total))?"
RANGE  = re.compile(FE + r"\s*[:=\-]?\s*" + NUM + r"\s*(?:%|per\s*cent)?\s*(?:-|\u2013|to)\s*" + NUM + r"\s*(?:%|per\s*cent)?", re.I)
SINGLE = re.compile(FE + r"\s*[:=\-]?\s*" + NUM + r"\s*(?:%|per\s*cent)?", re.I)
MATS = {"reject": r"reject", "sub_grade": r"sub[\s-]*grade", "CLO": r"\bCLO\b|calibrated\s+lump",
        "fines": r"\bfines\b", "ROM": r"\bROM\b|run[\s-]*of[\s-]*mine", "concentrate": r"concentrate",
        "dump": r"dump", "tailings": r"tailing"}
COLS = ["observation_id", "report_id", "mine_id", "reporting_year", "material_candidate", "material_type",
        "grade_original", "grade_value", "grade_min", "grade_max", "grade_unit", "grade_basis", "observation_type",
        "source_section", "source_item", "source_page", "source_text", "source_pdf",
        "verification_status", "modelling_eligibility", "review_flag"]

rr = pd.read_csv(C.REPORT_REGISTRY_CSV, dtype=str).fillna("").set_index("report_id").to_dict("index")
rows = []
for f in sorted(C.SECTION_DIR.glob("RPT_*.json")):
    d = json.loads(f.read_text(encoding="utf-8")); meta = rr.get(d["report_id"], {})
    for h in d["hits"]:
        ctx, used, cands = h["context"], [], []
        for m in RANGE.finditer(ctx):
            lo, hi = sorted((float(m.group(1)), float(m.group(2))))
            used.append(m.span()); cands.append((m, "", lo, hi))
        for m in SINGLE.finditer(ctx):
            if any(s <= m.start() < e for s, e in used): continue
            v = float(m.group(1)); cands.append((m, v, v, v))
        for m, val, lo, hi in cands:
            win = ctx[max(0, m.start()-200): m.start()+60]
            mats = [k for k, p in MATS.items() if re.search(p, win, re.I)]
            flag = []
            if len(mats) != 1: flag.append("material_ambiguous" if mats else "material_unknown")
            if hi > 100: flag.append("out_of_range")
            oid = hashlib.sha1(f"{d['report_id']}|{h['page']}|{h['item']}|{m.group(0)}|{ctx[max(0,m.start()-30):m.start()]}".encode()).hexdigest()[:10]
            rows.append({"observation_id": f"OBS_{oid}", "report_id": d["report_id"], "mine_id": meta.get("mine_id", ""),
                         "reporting_year": meta.get("reporting_year_confirmed", ""), "material_candidate": ";".join(mats),
                         "material_type": "", "grade_original": m.group(0).strip(), "grade_value": val,
                         "grade_min": lo, "grade_max": hi, "grade_unit": "% Fe", "grade_basis": "", "observation_type": "",
                         "source_section": h["section"], "source_item": h["item"], "source_page": h["page"],
                         "source_text": re.sub(r"\s+", " ", ctx[max(0, m.start()-150): m.end()+100]),
                         "source_pdf": d["filename"], "verification_status": "UNVERIFIED",
                         "modelling_eligibility": "", "review_flag": ";".join(flag)})
new = pd.DataFrame(rows, columns=COLS).drop_duplicates("observation_id")
if C.GRADE_OBS_CSV.exists():
    old = pd.read_csv(C.GRADE_OBS_CSV, dtype=str).fillna("")
    new = pd.concat([old, new[~new.observation_id.isin(old.observation_id)].astype(str)], ignore_index=True)
new.to_csv(C.GRADE_OBS_CSV, index=False)
new[new.review_flag.astype(str) != ""].to_csv(C.REVIEW_CSV, index=False)
print(len(new), "candidates ->", C.GRADE_OBS_CSV)
