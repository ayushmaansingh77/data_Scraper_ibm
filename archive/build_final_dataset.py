import re, json
import numpy as np
import pandas as pd
import config as C

rr = pd.read_csv(C.REPORT_REGISTRY_CSV, dtype=str).fillna("")
mines = pd.read_csv(C.MINE_REGISTRY2_CSV, dtype=str).fillna("").set_index("mine_id")
s3 = pd.read_csv(C.PROCESSED / "section3_items.csv", dtype=str).fillna("")

NUM = r"\d{1,2}(?:\.\d+)?"
RANGE = re.compile(rf"({NUM})\s*%?\s*(?:Fe)?\s*(?:to|-|\u2013)\s*(?:below\s*)?({NUM})\s*%?\s*Fe", re.I)
POINT = re.compile(rf"(?<![\d.+\-])(\d{{2}}\.\d+)\s*%\s*Fe|Fe\s*[:=]?\s*(\d{{2}}\.\d+)\s*%", re.I)

def body(t):
    t = re.sub(r"^3[a-z]\s+", "", t)
    return re.split(r"\b3[a-z]\s+(?=[A-Z])", t)[0].strip()

def parse_fe(b):
    p = POINT.search(b)
    if p:
        v = float(p.group(1) or p.group(2))
        return v, v, v, "POINT"
    r = RANGE.search(b)
    if r:
        lo, hi = sorted((float(r.group(1)), float(r.group(2))))
        return (lo + hi) / 2, lo, hi, "RANGE"
    return np.nan, np.nan, np.nan, ""

def first_numbers(b, k=2):
    nums = re.findall(r"(?<![\w.])(\d[\d,]*(?:\.\d+)?)(?![\w.]*%)", b)
    out = [float(n.replace(",", "")) for n in nums][:k]
    return out + [np.nan] * (k - len(out))

# weighted mean Fe from grade-class quantity table, if step06c produced it
wm = {}
q = C.PROCESSED / "section7_class_quantities.csv"
if q.exists() and q.stat().st_size:
    b = pd.read_csv(q)
    b["mid"] = (b.class_lo + b.class_hi) / 2
    b = b[b.groupby("report_id").report_id.transform("size") >= 3]
    for rid, grp in b.groupby("report_id"):
        grp = grp.drop_duplicates(["class_lo", "class_hi"], keep="last")
        if grp.qty_t.sum() > 0:
            wm[rid] = (np.average(grp.mid, weights=grp.qty_t), len(grp), grp.page.iloc[0])

rows = []
for r in rr.itertuples():
    sub = s3[s3.report_id == r.report_id]
    rec = {"report_id": r.report_id, "mine_id": r.mine_id, "reporting_year": r.reporting_year_confirmed,
           "source_pdf": r.filename}
    for item in ["3b", "3c", "3d", "3e", "3f", "3g"]:
        s = sub[sub["item"] == item]
        rec[f"s3_{item}_text"] = body(s.text.iloc[0])[:200] if len(s) else ""
        rec[f"s3_{item}_page"] = s.page.iloc[0] if len(s) else ""
    for item, name in [("3b", "rom"), ("3c", "saleable"), ("3d", "reject_qty"), ("3f", "subgrade_qty")]:
        n = first_numbers(rec[f"s3_{item}_text"])
        rec[f"{name}_t_col1"], rec[f"{name}_t_col2"] = n
    for item, name in [("3e", "reject"), ("3g", "subgrade")]:
        mid, lo, hi, kind = parse_fe(rec[f"s3_{item}_text"])
        rec[f"{name}_fe_mid"], rec[f"{name}_fe_min"], rec[f"{name}_fe_max"], rec[f"{name}_fe_kind"] = mid, lo, hi, kind
    if r.report_id in wm:
        rec["weighted_fe_from_classes"], rec["n_grade_classes"], rec["class_table_page"] = wm[r.report_id]
    # one label per row, best available first
    if rec["reject_fe_kind"] == "POINT":
        rec["fe_label"], rec["fe_label_type"], rec["fe_label_page"] = rec["reject_fe_mid"], "REJECT_POINT", rec["s3_3e_page"]
    elif rec["subgrade_fe_kind"] == "POINT":
        rec["fe_label"], rec["fe_label_type"], rec["fe_label_page"] = rec["subgrade_fe_mid"], "SUBGRADE_POINT", rec["s3_3g_page"]
    elif "weighted_fe_from_classes" in rec:
        rec["fe_label"], rec["fe_label_type"], rec["fe_label_page"] = rec["weighted_fe_from_classes"], "WEIGHTED_CLASS_MEAN", rec["class_table_page"]
    else:
        rec["fe_label"], rec["fe_label_type"], rec["fe_label_page"] = np.nan, "NONE", ""
    rows.append(rec)

d = pd.DataFrame(rows)
info = rr.set_index("report_id")
d["mine_name"] = d.mine_id.map(mines.mine_name)
d["ibm_mine_code"] = d.mine_id.map(mines.ibm_mine_code)
d["state"] = d.report_id.map(info.state)
d["district"] = d.report_id.map(info.district)
d["owner"] = d.report_id.map(info.owner) if "owner" in info else ""
d["ibm_region_office"] = d.source_pdf.str.extract(r"^\d{4}-\d{2}_([a-z]+)_", flags=re.I)[0].str.title()
d["latitude"] = d.mine_id.map(mines.latitude)
d["longitude"] = d.mine_id.map(mines.longitude)

first = ["mine_id", "mine_name", "ibm_mine_code", "state", "district", "ibm_region_office", "owner",
         "reporting_year", "fe_label", "fe_label_type", "fe_label_page", "report_id", "source_pdf"]
d = d[first + [c for c in d.columns if c not in first]]
out = C.FINAL / "mine_fe_dataset.csv"
d.to_csv(out, index=False)

print("saved:", out.resolve())
print("rows (mine-years):", len(d), "| unique mines:", d.mine_id.nunique())
print("\nfe_label_type:\n", d.fe_label_type.value_counts().to_string())
lab = d[d.fe_label_type != "NONE"]
print("\nmines with any label:", lab.mine_id.nunique())
print("mines with a POINT label:", d[d.fe_label_type.str.contains("POINT")].mine_id.nunique())
print("\nrows with Fe class range only (no point value): reject", (d.reject_fe_kind == "RANGE").sum(),
      "| subgrade", (d.subgrade_fe_kind == "RANGE").sum())
print(lab[["mine_name", "reporting_year", "fe_label", "fe_label_type"]].head(10).to_string(index=False))
