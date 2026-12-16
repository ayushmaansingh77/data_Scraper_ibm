import re, json
import pandas as pd
import config as C

rr = pd.read_csv(C.REPORT_REGISTRY_CSV, dtype=str).fillna("").set_index("report_id")
s3 = pd.read_csv(C.PROCESSED / "section3_items.csv", dtype=str).fillna("")

# ---------- Part A: what do 3e / 3g actually contain? ----------
def body(t):
    t = re.sub(r"^3[a-z]\s+", "", t)
    return re.split(r"\b3[a-z]\s+(?=[A-Z])", t)[0].strip()

def kind(b):
    if not re.search(r"\bFe\b", b, re.I):
        return "NONE_OR_NIL"
    if re.search(r"(?<![\d.+\-])\d{2}\.\d+\s*%?\s*Fe", b, re.I):
        return "POINT_DECIMAL"
    return "RANGE_OR_THRESHOLD"

a = s3[s3["item"].isin(["3e", "3g"])].copy()
a["body"] = a["text"].map(body)
a["kind"] = a["body"].map(kind)
a["mine_id"] = a.report_id.map(rr.mine_id)
a.to_csv(C.PROCESSED / "section3_grade_types.csv", index=False)

print("PART A: 3e / 3g content type")
print(pd.crosstab(a["item"], a["kind"]).to_string())
pt = a[a.kind == "POINT_DECIMAL"]
print("\nrows with a decimal point value:", len(pt), "| unique mines:", pt.mine_id.nunique())
pd.set_option("display.max_colwidth", 200)
print(pt[["report_id", "item", "body"]].head(12).to_string(index=False))
rg = a[a.kind == "RANGE_OR_THRESHOLD"]
norm = rg.body.str.lower().str.replace(r"[^a-z0-9+\-.%]", "", regex=True).str[:50]
print("\nmost common range texts (how repetitive?):")
print(norm.value_counts().head(6).to_string())

# ---------- Part B: grade-class quantity tables (Section 7 / Rule 45 style) ----------
pat_range = re.compile(
    r"(\d{2})\s*%?\s*(?:Fe)?\s*(?:-|–|to(?:\s+below)?)\s*(\d{2})\s*%?\s*Fe(?:\s*\([^)]*\))?\s*"
    r"(?:&ndash;|–|-|:|=)?\s*(\d[\d,]*(?:\.\d+)?)\s*(?:MT|T|tonnes?|mt\.?)?\b", re.I)
pat_above = re.compile(
    r"(\d{2})\s*%?\s*(?:and|&)\s*above\s*Fe(?:\s*\([^)]*\))?\s*(?:&ndash;|–|-|:|=)?\s*(\d[\d,]*(?:\.\d+)?)", re.I)
pat_below = re.compile(
    r"below\s*(\d{2})\s*%?\s*Fe(?:\s*\([^)]*\))?\s*(?:&ndash;|–|-|:|=)?\s*(\d[\d,]*(?:\.\d+)?)", re.I)
rows = []
for f in sorted(C.TEXT_DIR.glob("RPT_*.json")):
    d = json.loads(f.read_text(encoding="utf-8"))
    for pg in d["pages"]:
        t = re.sub(r"\s+", " ", pg["text"])
        for m in pat_range.finditer(t):
            lo, hi, qty = int(m.group(1)), int(m.group(2)), float(m.group(3).replace(",", ""))
            if 40 <= lo < hi <= 72 and qty >= 100:
                rows.append({"report_id": d["report_id"], "page": pg["page"],
                             "class_lo": lo, "class_hi": hi, "qty_t": qty,
                             "context": t[max(0, m.start() - 80): m.start()]})
        for m in pat_above.finditer(t):
            lo, qty = int(m.group(1)), float(m.group(2).replace(",", ""))
            if 55 <= lo <= 68 and qty >= 100:
                rows.append({"report_id": d["report_id"], "page": pg["page"],
                             "class_lo": lo, "class_hi": lo + 2, "qty_t": qty,
                             "context": t[max(0, m.start() - 80): m.start()]})
        for m in pat_below.finditer(t):
            hi, qty = int(m.group(1)), float(m.group(2).replace(",", ""))
            if 45 <= hi <= 65 and qty >= 100 and "to below" not in t[max(0, m.start()-10):m.start()+5].lower():
                rows.append({"report_id": d["report_id"], "page": pg["page"],
                             "class_lo": hi - 4, "class_hi": hi, "qty_t": qty,
                             "context": t[max(0, m.start() - 80): m.start()]})
b = pd.DataFrame(rows, columns=["report_id", "page", "class_lo", "class_hi", "qty_t", "context"])
b = b.drop_duplicates(["report_id", "page", "class_lo", "class_hi", "qty_t"])
b["mine_id"] = b.report_id.map(rr.mine_id)
b.to_csv(C.PROCESSED / "section7_class_quantities.csv", index=False)

per = b.groupby("report_id").size() if len(b) else pd.Series(dtype=int)
good = per[per >= 3].index
print("\nPART B: grade-class quantity matches:", len(b))
print("reports with >=3 grade classes with quantities:", len(good),
      "| unique mines:", b[b.report_id.isin(good)].mine_id.nunique())
for rid in list(good)[:3]:
    print("\n", rid)
    print(b[b.report_id == rid][["page", "class_lo", "class_hi", "qty_t"]].head(8).to_string(index=False))
