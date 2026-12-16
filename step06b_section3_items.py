import re, json
import pymupdf
import pandas as pd
import config as C

LABELS = {"b": "ROM_production", "c": "saleable_recovery", "d": "reject_quantity",
          "e": "reject_grade", "f": "subgrade_quantity", "g": "subgrade_grade"}
NEED = {"b": r"rom|run of mine|production", "c": r"saleable|sailable|recover", "d": r"reject",
        "e": r"grade.*reject|reject.*grade", "f": r"sub.?grade", "g": r"grade.*sub|sub.*grade"}

rr = pd.read_csv(C.REPORT_REGISTRY_CSV, dtype=str).fillna("").set_index("report_id")
ids = pd.read_csv(C.IDS_CSV, dtype=str).fillna("").set_index("report_id")

rows = []
found_rids = set()
for f in sorted(C.TEXT_DIR.glob("RPT_*.json")):
    d = json.loads(f.read_text(encoding="utf-8"))
    rid = d["report_id"]
    if rid in rr.index and rr.loc[rid].get("doc_type", "") in ("VIOLATION_NOTICE", "SCANNED"):
        continue
    for pg in d["pages"]:
        t = re.sub(r"\s+", " ", pg["text"])
        marks = list(re.finditer(r"(?<![\w.])3([b-g])\s+(?=[A-Za-z])", t))
        for i, m in enumerate(marks):
            end = marks[i + 1].start() if i + 1 < len(marks) else m.end() + 350
            seg = t[m.start(): min(end, m.start() + 450)]
            if re.search(NEED[m.group(1)], seg.lower()):
                found_rids.add(rid)
                rows.append({"report_id": rid, "page": pg["page"], "item": "3" + m.group(1),
                             "meaning": LABELS[m.group(1)], "text": seg, "parse_mode": "regex"})

# Table-aware fallback (e.g. 2023-24 Bhubaneswar p2 column-ordered PDFs)
def parse_pdf_tables(rid, pdf_path):
    out_rows = []
    doc = pymupdf.open(pdf_path)
    for pno, pg in enumerate(doc, 1):
        txt = pg.get_text("text")
        if not re.search(r"\b3[b-g]\b", txt):
            continue
        for tab in pg.find_tables().tables:
            cur_item, cols_acc = None, []
            def flush():
                if not cur_item:
                    return
                joined_cols = [" ".join(c for c in col if c).strip() for col in zip(*cols_acc)]
                joined_cols = [re.sub(r"\s+", " ", c) for c in joined_cols if c]
                seg = " ".join(joined_cols)
                if re.search(NEED[cur_item[1]], seg.lower()):
                    out_rows.append({"report_id": rid, "page": pno, "item": cur_item,
                                     "meaning": LABELS[cur_item[1]], "text": seg, "parse_mode": "table"})
            for row in tab.extract():
                cells = [re.sub(r"\s+", " ", (c or "").strip()) for c in row]
                c0 = cells[0] if cells else ""
                m = re.match(r"^3([b-g])$", c0, re.I)
                if m:
                    flush()
                    cur_item = "3" + m.group(1).lower()
                    cols_acc = [cells]
                elif cur_item and c0 == "":
                    cols_acc.append(cells)
                else:
                    flush()
                    cur_item, cols_acc = None, []
            flush()
    return out_rows

MPAS_PATS = [
    ("3b", "ROM_production",    r"(?<!\w)(?:Quantity\s+of\s+ROM\s+mineral\s+production(?:\s+proposed)?(?:\s*\([^)]*\))?)"),
    ("3c", "saleable_recovery", r"(?<!\w)(?:Recovery\s+of\s+sal(?:a|e|i)ble/usable\s+mineral\s+(?:quantity\s+)?from\s+ROM\s+production(?:\s*\(?in\s*T\)?)?)"),
    ("3d", "reject_quantity",   r"(?<!\w)(?:Quantity\s+of\s+mineral\s+reject(?:/Sub-grade)?\s+generation)"),
    ("3e", "reject_grade",      r"(?<!\w)(?:Grade\s+of\s+mineral\s+reject(?:/sub-grade)?\s+generation(?:\s+as\s+per\s+threshold\s+value\s+declared)?)"),
    ("3f", "subgrade_quantity", r"(?<!\w)(?:Quantity\s+of\s+sub-?\s*grade\s+mineral\s+generation)"),
    ("3g", "subgrade_grade",    r"(?<!\w)(?:Grade\s+of\s+sub-?\s*grade\s+mineral\s+generation)"),
]

def parse_mpas_text(rid):
    f = C.TEXT_DIR / f"{rid}.json"
    if not f.exists():
        return []
    d = json.loads(f.read_text(encoding="utf-8"))
    out_rows = []
    seen_items = set()
    for pg in d["pages"]:
        t = re.sub(r"\s+", " ", pg["text"])
        if not re.search(r"ROM\s+mineral\s+production|sal(?:a|e|i)ble/usable|mineral\s+reject", t, re.I):
            continue
        for item, meaning, pat in MPAS_PATS:
            if item in seen_items:
                continue
            m = re.search(pat, t, re.I)
            if m:
                seg = t[m.start(): m.start() + 350]
                # Stop at next numbered S.N. item or Violation/No Violation
                seg = re.split(r"\s+(?:No\s+Violation|Violation\s+under|\b[3-9]\s+(?:Recovery|Quantity|Grade|Manual))", seg, maxsplit=1)[0].strip()
                seen_items.add(item)
                out_rows.append({"report_id": rid, "page": pg["page"], "item": item,
                                 "meaning": meaning, "text": seg, "parse_mode": "mpas"})
    return out_rows

from collections import Counter
regex_counts = Counter(r["report_id"] for r in rows)
table_rids, mpas_rids = 0, 0
for rid in sorted(ids.index):
    if regex_counts[rid] >= 5:
        continue
    if rid in rr.index and rr.loc[rid].get("doc_type", "") in ("VIOLATION_NOTICE", "SCANNED"):
        continue
    t_rows = parse_pdf_tables(rid, C.PDF_DIR / ids.loc[rid, "relative_path"])
    if len(t_rows) > regex_counts[rid]:
        rows = [r for r in rows if r["report_id"] != rid]
        table_rids += 1
        rows.extend(t_rows)
    elif regex_counts[rid] == 0:
        m_rows = parse_mpas_text(rid)
        if m_rows:
            mpas_rids += 1
            rows.extend(m_rows)

out = pd.DataFrame(rows)
out.to_csv(C.PROCESSED / "section3_items.csv", index=False)
print(len(out), "item rows from", out.report_id.nunique(), "reports (regex:", len(found_rids), "| table fallback:", table_rids, "| mpas:", mpas_rids, ")")
print(out.item.value_counts().sort_index().to_string())
