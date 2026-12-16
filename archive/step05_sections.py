import re, json
import config as C

CTX, GAP = 500, 300
PATTERNS = [
    ("3", "3b_ROM_production",    r"\bROM\b|run[\s-]*of[\s-]*mine"),
    ("3", "3c_saleable_recovery", r"saleable|recover(?:y|ies)"),
    ("3", "3d_mineral_rejects",   r"mineral\s+rejects?|\brejects?\b"),
    ("3", "3f_subgrade",          r"sub[\s-]*grade"),
    ("7", "7_mineral_conservation", r"mineral\s+conservation|grade[\s-]*wise|\bCLO\b|calibrated\s+lump|\bfines\b|beneficiation"),
    ("9", "9_rule45_returns",     r"rule\s*45|annual\s+return|dispatch|closing\s+stock|opening\s+stock"),
]
for f in sorted(C.TEXT_DIR.glob("RPT_*.json")):
    d = json.loads(f.read_text(encoding="utf-8")); hits = []
    for pg in d["pages"]:
        t = pg["text"]
        for sec, item, pat in PATTERNS:
            last = -10**9
            for m in re.finditer(pat, t, re.I):
                if m.start() - last < GAP: continue
                last = m.start()
                hits.append({"section": sec, "item": item, "page": pg["page"], "matched": m.group(0),
                             "context": t[max(0, m.start()-CTX): m.end()+CTX]})
    (C.SECTION_DIR / f"{d['report_id']}.json").write_text(
        json.dumps({"report_id": d["report_id"], "filename": d["filename"], "hits": hits}, ensure_ascii=False, indent=1), encoding="utf-8")
print("done ->", C.SECTION_DIR)
