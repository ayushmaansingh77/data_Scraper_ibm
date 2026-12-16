import re, json
import pandas as pd
import config as C

got = set(pd.read_csv(C.PROCESSED / "section7_class_quantities.csv").report_id)
cls = re.compile(r"\d{2}\s*%?\s*(?:Fe)?\s*(?:-|\u2013|to)\s*\d{2}\s*%?\s*Fe", re.I)
rows = []
for f in sorted(C.TEXT_DIR.glob("RPT_*.json")):
    d = json.loads(f.read_text(encoding="utf-8"))
    if d["report_id"] in got:
        continue
    for pg in d["pages"]:
        t = re.sub(r"\s+", " ", pg["text"])
        n = len(cls.findall(t))
        nums = len(re.findall(r"\b\d{4,7}(?:\.\d+)?\b", t))
        if n >= 4 and nums >= 4:
            rows.append((d["report_id"], pg["page"], n, t))
print("reports with a likely missed grade-class table:", len({r[0] for r in rows}))
seen = set()
for rid, page, n, t in rows:
    if rid in seen or len(seen) >= 4:
        continue
    seen.add(rid)
    i = cls.search(t).start()
    print(f"\n=== {rid} page {page} ({n} classes) ===")
    print(t[max(0, i - 150): i + 700])
