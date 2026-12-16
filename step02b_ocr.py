import sys, io, json
import fitz
import pytesseract
from PIL import Image
import pandas as pd
from tqdm import tqdm
import config as C

pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
DPI = 300

limit = int(sys.argv[1]) if len(sys.argv) > 1 else None
tri = pd.read_csv(C.TRIAGE2_CSV)
ids = pd.read_csv(C.IDS_CSV)
todo = tri[tri.likely_scanned == True].merge(ids[["report_id", "relative_path"]], on="report_id")
if limit:
    todo = todo.head(limit)

for r in tqdm(todo.itertuples(), total=len(todo)):
    out_file = C.TEXT_DIR / f"{r.report_id}.json"
    if out_file.exists() and json.loads(out_file.read_text(encoding="utf-8")).get("ocr"):
        continue  # already OCRed
    doc = fitz.open(C.PDF_DIR / r.relative_path)
    pages = []
    for i, pg in enumerate(doc, 1):
        pix = pg.get_pixmap(dpi=DPI)
        img = Image.open(io.BytesIO(pix.tobytes("png")))
        text = pytesseract.image_to_string(img, lang="eng", config="--psm 6")
        pages.append({"page": i, "text": text})
    out = {"report_id": r.report_id, "filename": r.filename, "page_count": len(pages),
           "text_pages": sum(len(p["text"].strip()) >= 100 for p in pages),
           "ocr": True, "pages": pages}
    out_file.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print("OCR done. Now re-run step03, step04, step05 and step06.")
