import pandas as pd
import config as C

pdfs = sorted(C.PDF_DIR.rglob("*.pdf"), key=lambda p: p.name.lower())
old = pd.read_csv(C.IDS_CSV) if C.IDS_CSV.exists() else pd.DataFrame(columns=["report_id", "relative_path"])
known = dict(zip(old["relative_path"], old["report_id"]))
n = len(old) + 1
rows = []
for p in pdfs:
    rel = str(p.relative_to(C.PDF_DIR))
    rid = known.get(rel)
    if rid is None:
        rid = f"RPT_{n:04d}"; n += 1
    rows.append({"report_id": rid, "relative_path": rel, "filename": p.name})
pd.DataFrame(rows).to_csv(C.IDS_CSV, index=False)
print(len(rows), "PDFs ->", C.IDS_CSV)
