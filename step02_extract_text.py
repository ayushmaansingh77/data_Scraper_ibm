import sys, json
import fitz  # PyMuPDF
import pandas as pd
from tqdm import tqdm
import config as C

limit = int(sys.argv[1]) if len(sys.argv) > 1 else None
ids = pd.read_csv(C.IDS_CSV)
if limit: ids = ids.head(limit)
rows = []
for r in tqdm(ids.itertuples(), total=len(ids)):
    try:
        doc = fitz.open(C.PDF_DIR / r.relative_path)
    except Exception as e:
        rows.append({"report_id": r.report_id, "filename": r.filename, "status": f"ERROR {e}"}); continue
    pages, text_pages = [], 0
    for i, pg in enumerate(doc, 1):
        t = pg.get_text("text")
        text_pages += len(t.strip()) >= 100
        pages.append({"page": i, "text": t})
    n = len(pages)
    out = {"report_id": r.report_id, "filename": r.filename, "page_count": n,
           "text_pages": text_pages, "pages": pages}
    (C.TEXT_DIR / f"{r.report_id}.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    rows.append({"report_id": r.report_id, "filename": r.filename, "page_count": n, "text_pages": text_pages,
                 "total_chars": sum(len(p["text"]) for p in pages),
                 "likely_scanned": n > 0 and text_pages / n < 0.5, "status": "OK"})
pd.DataFrame(rows).to_csv(C.TRIAGE2_CSV, index=False)
print("Likely scanned (need OCR):", sum(bool(r.get("likely_scanned")) for r in rows))
