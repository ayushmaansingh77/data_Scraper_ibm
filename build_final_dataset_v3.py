import re
import numpy as np
import pandas as pd
from pyproj import Transformer
import config as C

rr = pd.read_csv(C.REPORT_REGISTRY_CSV, dtype=str).fillna("")
mines = pd.read_csv(C.MINE_REGISTRY2_CSV, dtype=str).fillna("").set_index("mine_id")
s3 = pd.read_csv(C.PROCESSED / "section3_items.csv", dtype=str).fillna("")
s9g = pd.read_csv(C.PROCESSED / "section9_and_geo.csv", dtype=str).fillna("").set_index("report_id")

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
    s = re.sub(r"\b(?:FY\s*)?20\d{2}\s*[-\u2013/]\s*(?:20)?\d{2}\b", " ", b, flags=re.I)
    s = re.sub(r"\b20[12]\d\b", " ", s)
    s = re.sub(r"\bRule\s*\d+\b", " ", s, flags=re.I)
    s = re.sub(r"\d+(?:\.\d+)?\s*%", " ", s)
    toks = re.findall(
        r"(?<![\w.])(\d[\d,]*(?:\.\d+)?)(?![\w.])"
        r"|\b(nil|none|no\s+proposal(?:\s+for[^.]*)?|no\s+mineral\s+reject(?:\s+generated)?)\b",
        s, flags=re.I
    )
    vals = []
    for num_str, zero_str in toks:
        if num_str:
            vals.append(float(num_str.replace(",", "")))
        elif zero_str:
            vals.append(0.0)
    big = [v for v in vals if v >= 10 or v == 0.0]
    if len(big) >= 2:
        vals = big
    out = vals[:k]
    return out + [np.nan] * (k - len(out))

# Weighted mean Fe + total class quantity sum from section7_class_quantities.csv
wm = {}
q = C.PROCESSED / "section7_class_quantities.csv"
if q.exists() and q.stat().st_size:
    b = pd.read_csv(q)
    b["mid"] = (b.class_lo + b.class_hi) / 2
    b = b[b.groupby("report_id").report_id.transform("size") >= 3]
    for rid, grp in b.groupby("report_id"):
        grp = grp.drop_duplicates(["class_lo", "class_hi"], keep="last")
        qty_sum = float(grp.qty_t.sum())
        if qty_sum > 0:
            wm[rid] = (float(np.average(grp.mid, weights=grp.qty_t)), len(grp), int(grp.page.iloc[0]), qty_sum)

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
        rec["fe_weighted_label"], rec["n_grade_classes"], rec["class_table_page"], rec["class_qty_sum_t"] = wm[r.report_id]
    else:
        rec["fe_weighted_label"], rec["n_grade_classes"], rec["class_table_page"], rec["class_qty_sum_t"] = np.nan, np.nan, "", np.nan

    if rec["reject_fe_kind"] == "POINT":
        rec["fe_point_label"], rec["fe_point_type"] = rec["reject_fe_mid"], "REJECT_POINT"
    elif rec["subgrade_fe_kind"] == "POINT":
        rec["fe_point_label"], rec["fe_point_type"] = rec["subgrade_fe_mid"], "SUBGRADE_POINT"
    else:
        rec["fe_point_label"], rec["fe_point_type"] = np.nan, ""

    # Primary cross-state Fe label: weighted class mean first, else point
    if pd.notna(rec["fe_weighted_label"]):
        rec["fe_label"], rec["fe_label_type"], rec["fe_label_page"] = rec["fe_weighted_label"], "WEIGHTED_CLASS_MEAN", rec["class_table_page"]
    elif pd.notna(rec["fe_point_label"]):
        rec["fe_label"], rec["fe_label_type"], rec["fe_label_page"] = rec["fe_point_label"], rec["fe_point_type"], (rec["s3_3e_page"] if rec["fe_point_type"] == "REJECT_POINT" else rec["s3_3g_page"])
    else:
        rec["fe_label"], rec["fe_label_type"], rec["fe_label_page"] = np.nan, "NONE", ""

    g9 = s9g.loc[r.report_id] if r.report_id in s9g.index else {}
    rec["s9e_page"] = g9.get("s9e_page", "")
    rec["mr_qty_9e_t"] = pd.to_numeric(g9.get("mr_qty_9e_t", ""), errors="coerce")
    rec["district_pdf"] = g9.get("district_pdf", "")
    rec["latitude_pdf"] = pd.to_numeric(g9.get("latitude_pdf", ""), errors="coerce")
    rec["longitude_pdf"] = pd.to_numeric(g9.get("longitude_pdf", ""), errors="coerce")
    rec["utm_n"] = pd.to_numeric(g9.get("utm_n", ""), errors="coerce")
    rec["utm_e"] = pd.to_numeric(g9.get("utm_e", ""), errors="coerce")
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

# --- 1. Convert UTM Zone 45N (EPSG:32645) -> WGS84 (EPSG:4326) ---
tf45 = Transformer.from_crs("EPSG:32645", "EPSG:4326", always_xy=True)
utm_mask = d["utm_e"].notna() & d["utm_n"].notna()
d["latitude_utm"] = np.nan
d["longitude_utm"] = np.nan
d["coord_source"] = np.where(d["latitude_pdf"].notna(), "PDF_LATLON", "")
if utm_mask.any():
    lons, lats = tf45.transform(d.loc[utm_mask, "utm_e"].values, d.loc[utm_mask, "utm_n"].values)
    d.loc[utm_mask, "longitude_utm"] = np.round(lons, 6)
    d.loc[utm_mask, "latitude_utm"] = np.round(lats, 6)
    in_odisha_box = (lats >= 21.0) & (lats <= 22.8) & (lons >= 83.5) & (lons <= 87.5)
    print(f"\nUTM converted: {int(utm_mask.sum())} rows | inside Odisha bbox: {int(in_odisha_box.sum())}")
    print(d.loc[utm_mask, ["report_id", "mine_name", "district", "utm_e", "utm_n", "latitude_utm", "longitude_utm"]].to_string(index=False))

d["latitude"] = d["latitude_pdf"].fillna(d["latitude_utm"])
d["longitude"] = d["longitude_pdf"].fillna(d["longitude_utm"])
d.loc[(d["coord_source"] == "") & d["latitude_utm"].notna(), "coord_source"] = "UTM_45N_DUMP"

# --- 2. Reject share, reject_reported, and quality flags ---
rom_act = d["rom_t_col2"]
rej_act = d["reject_qty_t_col2"]
d["reject_reported"] = rej_act > 0
d["reject_share"] = np.where((rom_act > 0) & rej_act.notna(), rej_act / rom_act, np.nan)
d["reject_share_alt"] = np.where((rom_act > 0) & d["mr_qty_9e_t"].notna(), d["mr_qty_9e_t"] / rom_act, np.nan)
d["reject_share_diff"] = (d["reject_share"] - d["reject_share_alt"]).abs()
d["reject_share_mismatch_gt_10pct"] = d["reject_share_diff"] > 0.10

qflags = []
for _, r in d.iterrows():
    f = []
    if pd.isna(r["rom_t_col2"]):
        f.append("MISSING_ROM")
    elif r["rom_t_col2"] <= 1000:
        f.append("ROM_LE_1000")
    if pd.notna(r["reject_qty_t_col2"]) and pd.notna(r["rom_t_col2"]) and r["reject_qty_t_col2"] > r["rom_t_col2"]:
        f.append("REJECT_GT_ROM")
    qflags.append(";".join(f))
d["qty_quality_flag"] = qflags
d["reject_share_sorted"] = np.where(d["reject_reported"] & (d["qty_quality_flag"] == ""), d["reject_share"], np.nan)

# --- 3. Class-sum vs ROM & Saleable check ---
d["class_sum_to_rom"] = np.where((rom_act > 0) & d["class_qty_sum_t"].notna(), d["class_qty_sum_t"] / rom_act, np.nan)
d["class_sum_to_saleable"] = np.where((d["saleable_t_col2"] > 0) & d["class_qty_sum_t"].notna(), d["class_qty_sum_t"] / d["saleable_t_col2"], np.nan)
cflags = []
for _, r in d.iterrows():
    if pd.isna(r["class_qty_sum_t"]):
        cflags.append("")
    elif pd.isna(r["class_sum_to_rom"]):
        cflags.append("NO_ROM_FOR_CHECK")
    elif r["class_sum_to_rom"] > 1.15:
        cflags.append("GT_115_PCT_ROM")
    elif r["class_sum_to_rom"] < 0.10:
        cflags.append("LT_10_PCT_ROM")
    else:
        cflags.append("OK")
d["class_sum_flag"] = cflags

# --- 4. Inspect duplicate mine-years & deduplicate ---
dups = d[d.duplicated(["mine_id", "reporting_year"], keep=False)].sort_values(["mine_id", "reporting_year", "report_id"])
print(f"\nDuplicate mine-year rows before dedup: {len(dups)} ({dups.groupby(['mine_id', 'reporting_year']).ngroups} pairs)")
dups.to_csv(C.PROCESSED / "duplicate_mine_years.csv", index=False)

d["_score"] = (
    (d["rom_t_col2"] > 1000).astype(int) * 3
    + d["rom_t_col2"].notna().astype(int) * 2
    + d["reject_qty_t_col2"].notna().astype(int) * 2
    + d["fe_label"].notna().astype(int) * 2
    + d["mr_qty_9e_t"].notna().astype(int)
    + d["latitude"].notna().astype(int)
)
d = d.sort_values(["mine_id", "reporting_year", "_score", "report_id"], ascending=[True, True, False, True])
d = d.drop_duplicates(["mine_id", "reporting_year"], keep="first").drop(columns="_score").reset_index(drop=True)

# Update mine_registry.csv with converted coords & areas
mines_u = mines.copy()
for col_src, col_dst in [("latitude", "latitude"), ("longitude", "longitude")]:
    agg = d.dropna(subset=[col_src]).groupby("mine_id")[col_src].first().astype(str)
    blank = mines_u[col_dst] == ""
    mines_u.loc[blank, col_dst] = mines_u.index.to_series()[blank].map(agg).fillna("")
for col in ["coord_source", "lease_area_ha", "pit_area_ha"]:
    agg = d.dropna(subset=[col]).groupby("mine_id")[col].first().astype(str)
    mines_u[col] = mines_u.index.to_series().map(agg).fillna("")
mines_u.reset_index().to_csv(C.MINE_REGISTRY2_CSV, index=False)

first = [
    "mine_id", "mine_name", "ibm_mine_code", "state", "district", "ibm_region_office", "owner",
    "reporting_year", "rom_t_col2", "saleable_t_col2", "reject_qty_t_col2",
    "reject_reported", "reject_share", "reject_share_sorted", "qty_quality_flag",
    "mr_qty_9e_t", "reject_share_alt", "reject_share_mismatch_gt_10pct",
    "fe_label", "fe_label_type", "fe_weighted_label", "class_qty_sum_t", "class_sum_to_rom", "class_sum_flag",
    "latitude", "longitude", "coord_source", "lease_area_ha", "pit_area_ha", "report_id", "source_pdf"
]
d = d[first + [c for c in d.columns if c not in first]]
out = C.FINAL / "mine_fe_dataset_v3.csv"
d.to_csv(out, index=False)

print("\n=== V3 DATASET SUMMARY ===")
print("saved:", out.resolve())
print("rows (unique mine-years):", len(d), "| unique mines:", d.mine_id.nunique())
print("reject_reported=True:", int(d.reject_reported.sum()), "| reject_share_sorted (clean nonzero):", int(d.reject_share_sorted.notna().sum()))
print("  reject_share_sorted by state:", d[d.reject_share_sorted.notna()].state.value_counts().to_dict())
print("fe_weighted_label:", int(d.fe_weighted_label.notna().sum()), "rows from", d[d.fe_weighted_label.notna()].mine_id.nunique(), "mines")
print("  fe_weighted_label by state:", d[d.fe_weighted_label.notna()].state.value_counts().to_dict())
print("  class_sum_flag:", d[d.class_sum_flag != ""].class_sum_flag.value_counts().to_dict())
print("qty_quality_flag:", d[d.qty_quality_flag != ""].qty_quality_flag.value_counts().to_dict())
print("mines with coordinates:", d[d.latitude.notna()].mine_id.nunique(), "rows:", int(d.latitude.notna().sum()))
