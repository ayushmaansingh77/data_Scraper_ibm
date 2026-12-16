import re
import numpy as np
import pandas as pd
import config as C

rr = pd.read_csv(C.REPORT_REGISTRY_CSV, dtype=str).fillna("")
mines = pd.read_csv(C.MINE_REGISTRY2_CSV, dtype=str).fillna("").set_index("mine_id")
s3 = pd.read_csv(C.PROCESSED / "section3_items.csv", dtype=str).fillna("")
s9g = pd.read_csv(C.PROCESSED / "section9_and_geo.csv", dtype=str).fillna("").set_index("report_id")

# Document-type filter: keep inspection reports only (drop violation notices & un-OCRed scanned PDFs)
if "doc_type" in rr.columns:
    dropped = rr[rr.doc_type != "INSPECTION_REPORT"].doc_type.value_counts().to_dict()
    rr = rr[rr.doc_type == "INSPECTION_REPORT"].copy()
    print("Filtered to INSPECTION_REPORT:", len(rr), "| dropped:", dropped)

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
    # Clean out financial years (2023-24), standalone years (2020-2026), Rule 45, and percentages
    s = re.sub(r"\b(?:FY\s*)?20\d{2}\s*[-\u2013/]\s*(?:20)?\d{2}\b", " ", b, flags=re.I)
    s = re.sub(r"\b20[12]\d\b", " ", s)
    s = re.sub(r"\bRule\s*\d+\b", " ", s, flags=re.I)
    s = re.sub(r"\d+(?:\.\d+)?\s*%", " ", s)
    # Tokenize numbers and explicit zero phrases (Nil / None / No proposal / No mineral reject)
    toks = re.findall(
        r"(?<![\w.])(\d[\d,]*(?:\.\d+)?)(?![\w.])"
        r"|\b(nil|none|no\s+proposal(?:\s+for[^.]*)?|no\s+mineral\s+reject(?:\s+generated)?)\b",
        s, flags=re.I
    )
    vals = []
    for num_str, zero_str in toks:
        if num_str:
            v = float(num_str.replace(",", ""))
            # Skip tiny single-digit index/serial numbers when larger quantities are present
            vals.append(v)
        elif zero_str:
            vals.append(0.0)
    # If there are >=2 values >= 10, drop isolated 1-digit integers (e.g., "Iron 1499826 1 Iron 4232323")
    big = [v for v in vals if v >= 10 or v == 0.0]
    if len(big) >= 2:
        vals = big
    out = vals[:k]
    return out + [np.nan] * (k - len(out))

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
           "source_pdf": r.filename, "doc_type": getattr(r, "doc_type", "")}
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
    if rec["reject_fe_kind"] == "POINT":
        rec["fe_label"], rec["fe_label_type"], rec["fe_label_page"] = rec["reject_fe_mid"], "REJECT_POINT", rec["s3_3e_page"]
    elif rec["subgrade_fe_kind"] == "POINT":
        rec["fe_label"], rec["fe_label_type"], rec["fe_label_page"] = rec["subgrade_fe_mid"], "SUBGRADE_POINT", rec["s3_3g_page"]
    elif "weighted_fe_from_classes" in rec:
        rec["fe_label"], rec["fe_label_type"], rec["fe_label_page"] = rec["weighted_fe_from_classes"], "WEIGHTED_CLASS_MEAN", rec["class_table_page"]
    else:
        rec["fe_label"], rec["fe_label_type"], rec["fe_label_page"] = np.nan, "NONE", ""

    # Section 9e + geo/area
    g9 = s9g.loc[r.report_id] if r.report_id in s9g.index else {}
    rec["s9e_page"] = g9.get("s9e_page", "")
    rec["mr_qty_9e_t"] = pd.to_numeric(g9.get("mr_qty_9e_t", ""), errors="coerce")
    rec["district_pdf"] = g9.get("district_pdf", "")
    rec["latitude_pdf"] = pd.to_numeric(g9.get("latitude_pdf", ""), errors="coerce")
    rec["longitude_pdf"] = pd.to_numeric(g9.get("longitude_pdf", ""), errors="coerce")
    rec["utm_n"] = g9.get("utm_n", "")
    rec["utm_e"] = g9.get("utm_e", "")
    rec["lease_area_ha"] = pd.to_numeric(g9.get("lease_area_ha", ""), errors="coerce")
    rec["pit_area_ha"] = pd.to_numeric(g9.get("pit_area_ha", ""), errors="coerce")
    rows.append(rec)

d = pd.DataFrame(rows)
info = rr.set_index("report_id")
d["mine_name"] = d.mine_id.map(mines.mine_name)
d["ibm_mine_code"] = d.mine_id.map(mines.ibm_mine_code)

code_state = {"ORI": "Odisha", "KAR": "Karnataka", "BHR": "Jharkhand", "JHK": "Jharkhand",
              "CHH": "Chhattisgarh", "GOA": "Goa", "MAH": "Maharashtra", "RAJ": "Rajasthan"}
d["state"] = d.report_id.map(info.state).replace("", np.nan)
d["state"] = d["state"].fillna(d.ibm_mine_code.astype(str).str[2:5].map(code_state)).fillna("")
d["district"] = d.report_id.map(info.district).replace("", np.nan)
d["district"] = d["district"].fillna(d["district_pdf"].replace("", np.nan)).fillna("")
d["owner"] = d.report_id.map(info.owner) if "owner" in info else ""
d["ibm_region_office"] = d.source_pdf.str.extract(r"^\d{4}-\d{2}_([a-z]+)_", flags=re.I)[0].str.title()

# Target = col2 (actual) reject_share & subgrade_share + 9e cross-check
rom_act = d["rom_t_col2"]
rej_act = d["reject_qty_t_col2"]
sub_act = d["subgrade_qty_t_col2"]
d["reject_share"] = np.where((rom_act > 0) & rej_act.notna(), rej_act / rom_act, np.nan)
d["subgrade_share"] = np.where((rom_act > 0) & sub_act.notna(), sub_act / rom_act, np.nan)
d["reject_share_alt"] = np.where((rom_act > 0) & d["mr_qty_9e_t"].notna(), d["mr_qty_9e_t"] / rom_act, np.nan)
d["reject_share_diff"] = (d["reject_share"] - d["reject_share_alt"]).abs()
d["reject_share_mismatch_gt_10pct"] = d["reject_share_diff"] > 0.10

# Update mine_registry with PDF coords / area where blank
mines_u = mines.copy()
for col_src, col_dst in [("latitude_pdf", "latitude"), ("longitude_pdf", "longitude")]:
    agg = d.dropna(subset=[col_src]).groupby("mine_id")[col_src].first().astype(str)
    blank = mines_u[col_dst] == ""
    mines_u.loc[blank, col_dst] = mines_u.index.to_series()[blank].map(agg).fillna("")
for col in ["lease_area_ha", "pit_area_ha"]:
    agg = d.dropna(subset=[col]).groupby("mine_id")[col].first().astype(str)
    mines_u[col] = mines_u.index.to_series().map(agg).fillna("")
mines_u.reset_index().to_csv(C.MINE_REGISTRY2_CSV, index=False)

first = ["mine_id", "mine_name", "ibm_mine_code", "state", "district", "ibm_region_office", "owner",
         "reporting_year", "doc_type", "rom_t_col2", "reject_qty_t_col2", "reject_share",
         "mr_qty_9e_t", "reject_share_alt", "reject_share_diff", "reject_share_mismatch_gt_10pct",
         "fe_label", "fe_label_type", "latitude_pdf", "longitude_pdf", "lease_area_ha", "pit_area_ha",
         "report_id", "source_pdf"]
d = d[first + [c for c in d.columns if c not in first]]
out = C.FINAL / "mine_fe_dataset_v2.csv"
d.to_csv(out, index=False)

print("saved:", out.resolve())
print("rows:", len(d), "| unique mines:", d.mine_id.nunique())
print("rom_t_col2 non-null:", d.rom_t_col2.notna().sum(), "| reject_qty_t_col2 non-null:", d.reject_qty_t_col2.notna().sum())
print("reject_share valid:", d.reject_share.notna().sum(), "| reject_share_alt valid:", d.reject_share_alt.notna().sum())
print("both shares present:", (d.reject_share.notna() & d.reject_share_alt.notna()).sum(),
      "| differ > 10%:", int(d.reject_share_mismatch_gt_10pct.sum()))
print("coords in PDF:", d.latitude_pdf.notna().sum(), "| lease_area_ha:", d.lease_area_ha.notna().sum(), "| pit_area_ha:", d.pit_area_ha.notna().sum())
