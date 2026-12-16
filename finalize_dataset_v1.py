import json, re, math
import numpy as np
import pandas as pd
from pyproj import Transformer
import config as C

# 1. Load labels_v1.csv
df = pd.read_csv(C.FINAL / "labels_v1.csv", dtype={"mine_id": str, "report_id": str})

# Merge M0130 -> M0018 (both MAHAPARBAT, 303m apart)
df.loc[df["mine_id"] == "M0130", "mine_id"] = "M0018"
rr = pd.read_csv(C.REPORT_REGISTRY_CSV, dtype=str).fillna("")
rr.loc[rr["mine_id"] == "M0130", "mine_id"] = "M0018"
rr.to_csv(C.REPORT_REGISTRY_CSV, index=False)

mines = pd.read_csv(C.MINE_REGISTRY2_CSV, dtype=str).fillna("")
mines = mines[mines["mine_id"] != "M0130"].copy()
mines.to_csv(C.MINE_REGISTRY2_CSV, index=False)

# 2. Build old_id -> new_id crosswalk from mine_fe_dataset_v2.csv (if present) + mine_registry_backup.csv
xw_rows = []
v2_path = C.FINAL / "mine_fe_dataset_v2.csv"
if v2_path.exists():
    v2 = pd.read_csv(v2_path, dtype={"mine_id": str, "report_id": str})
    cur_map = df.set_index("report_id")["mine_id"].to_dict()
    for r in v2.itertuples():
        new_id = cur_map.get(r.report_id, "")
        if new_id:
            xw_rows.append({
                "old_mine_id": r.mine_id,
                "new_mine_id": new_id,
                "report_id": r.report_id,
                "ibm_mine_code": r.ibm_mine_code if pd.notna(r.ibm_mine_code) else "",
                "mine_name": r.mine_name if pd.notna(r.mine_name) else "",
            })
xw = pd.DataFrame(xw_rows).drop_duplicates(["old_mine_id", "new_mine_id"])
xw.to_csv(C.PROCESSED / "mine_id_crosswalk.csv", index=False)
print(f"Saved mine_id_crosswalk.csv: {len(xw)} mappings")

# 3. Assign cv_group_id (merge <500m adjacent mines + M0086/M0093 into same CV fold)
adj = {}
def link(a, b):
    adj.setdefault(a, set()).add(b)
    adj.setdefault(b, set()).add(a)

link("M0086", "M0093")  # Raikela And Tantra & Tantra Iron Ore Mine (285m)
link("M0020", "M0051")  # Oraghat & Adaghat (310m)
for r in df[df["nearby_mine_flag"].fillna("") != ""].itertuples():
    for tok in str(r.nearby_mine_flag).split(";"):
        m = re.match(r"(M\d+)", tok.strip())
        if m:
            link(r.mine_id, m.group(1))

cv_grp = {}
for mid in df["mine_id"].unique():
    if mid in cv_grp:
        continue
    comp, stack = set(), [mid]
    while stack:
        cur = stack.pop()
        if cur in comp:
            continue
        comp.add(cur)
        stack.extend(adj.get(cur, []))
    gid = min(comp)
    for c in comp:
        cv_grp[c] = gid
df["cv_group_id"] = df["mine_id"].map(cv_grp)

# 4. Add DMS vs UTM comparison columns for the 6 dual-format reports
TF_45N = Transformer.from_crs("EPSG:32645", "EPSG:4326", always_xy=True)
def hav_km(a1, o1, a2, o2):
    R = 6371.0
    a = math.sin(math.radians(a2-a1)/2)**2 + math.cos(math.radians(a1))*math.cos(math.radians(a2))*math.sin(math.radians(o2-o1)/2)**2
    return round(2 * R * math.asin(math.sqrt(a)), 3)

def dms_to_dd(d, m, s):
    return round(float(d) + float(m) / 60.0 + float(s) / 3600.0, 6)

DMS_NUM = r"(\d{1,3})\s*[°º]\s*(\d{1,2})\s*['′’]{1,2}\s*(\d{1,2}(?:\.\d+)?)\s*[\"″”]{0,2}"
DMS_PATS = [
    re.compile(r"N\s*" + DMS_NUM + r"[^0-9]{1,25}E\s*" + DMS_NUM, re.I),
    re.compile(DMS_NUM + r"\s*N\b[^0-9]{1,35}" + DMS_NUM + r"\s*E\b", re.I),
    re.compile(r"Lat(?:itude)?\s*[:\-]?\s*" + DMS_NUM + r".{1,35}(?:Lon|Log)(?:gitude)?\s*[:\-]?\s*" + DMS_NUM, re.I),
]
E_PAT = r"(?:\bE\s*[-:=]?\s*(\d{6}(?:\.\d+)?)\b|\b(\d{6}(?:\.\d+)?)\s*E\b)"
N_PAT = r"(?:\bN\s*[-:=]?\s*([12]\d{6}(?:\.\d+)?)\b|\b([12]\d{6}(?:\.\d+)?)\s*N\b)"
UTM_EN = re.compile(E_PAT + r"[^0-9\n]{1,30}" + N_PAT, re.I)
UTM_NE = re.compile(N_PAT + r"[^0-9\n]{1,30}" + E_PAT, re.I)

dms_lats, dms_lons, utm_lats, utm_lons, dists = [], [], [], [], []
for r in df.itertuples():
    f = C.TEXT_DIR / f"{r.report_id}.json"
    dlat = dlon = ulat = ulon = dist = np.nan
    if f.exists():
        full = re.sub(r"\s+", " ", "\n".join(p["text"] for p in json.loads(f.read_text(encoding="utf-8"))["pages"]))
        for pat in DMS_PATS:
            m = pat.search(full)
            if m:
                la, lo = dms_to_dd(m.group(1), m.group(2), m.group(3)), dms_to_dd(m.group(4), m.group(5), m.group(6))
                if 15 <= la <= 26 and 80 <= lo <= 90:
                    dlat, dlon = la, lo; break
        m_en = UTM_EN.search(full)
        m_ne = UTM_NE.search(full)
        if m_en or m_ne:
            if m_en:
                e, n = float(m_en.group(1) or m_en.group(2)), float(m_en.group(3) or m_en.group(4))
            else:
                n, e = float(m_ne.group(1) or m_ne.group(2)), float(m_ne.group(3) or m_ne.group(4))
            if 2_100_000 <= n <= 2_700_000 and 200_000 <= e <= 650_000:
                lo45, la45 = TF_45N.transform(e, n)
                ulat, ulon = round(la45, 6), round(lo45, 6)
        if pd.notna(dlat) and pd.notna(ulat):
            dist = hav_km(dlat, dlon, ulat, ulon)
    dms_lats.append(dlat); dms_lons.append(dlon)
    utm_lats.append(ulat); utm_lons.append(ulon)
    dists.append(dist)

df["dms_lat"] = dms_lats
df["dms_lon"] = dms_lons
df["utm_lat"] = utm_lats
df["utm_lon"] = utm_lons
df["dms_utm_dist_km"] = dists

# 5. Apply PDF-verified outlier corrections
def fix_row(rid, **kwargs):
    idx = df.index[df["report_id"] == rid]
    for k, v in kwargs.items():
        df.loc[idx, k] = v

fix_row("RPT_0116", reject_qty_t_col2=178245.0, audit_note="PDF 3d='178, 245 Tonnes'; space after comma fixed")
fix_row("RPT_0098", rom_t_col2=5627775.0, reject_qty_t_col2=564611.0, audit_note="PDF 3b/3d Iron actuals='5,627,775' & '564, 611' (was Mn proposed)")
fix_row("RPT_0109", reject_qty_t_col2=139097.0, audit_note="PDF 3d='139,097 Tonnes'; stray 45% Fe fixed")
fix_row("RPT_0245", reject_qty_t_col2=269440.0, audit_note="PDF 3d='269440MT'; unit-attached number fixed")
fix_row("RPT_0132", rom_t_col2=np.nan, saleable_t_col2=np.nan, reject_qty_t_col2=np.nan,
        qty_quality_flag="NON_WORKING_MINE", audit_note="PDF: non-working since 1999; removed stray 1999")
fix_row("RPT_0241", saleable_t_col2=0.0, qty_quality_flag="ALL_REJECT_NO_SALEABLE",
        audit_note="PDF 3b=7300 Iron, 3c=0.00 Iron, 3d=7300 Iron")
fix_row("RPT_0150", qty_quality_flag="ROM_LT_SALEABLE_CHECK",
        audit_note="PDF 3b literally says 173933 vs 3c=1191029.17; keep flagged")

# Recompute reject_reported, reject_share, reject_share_sorted, reject_outlier_flag
rom = df["rom_t_col2"]
rej = df["reject_qty_t_col2"]
df["reject_reported"] = rej > 0
df["reject_share"] = np.where((rom > 0) & rej.notna(), rej / rom, np.nan)
df["reject_share_sorted"] = np.where(df["reject_reported"] & (df["qty_quality_flag"].fillna("") == ""), df["reject_share"], np.nan)
rs = df["reject_share_sorted"]
df["reject_outlier_flag"] = np.where(
    rs.notna() & (rs < 0.01), "LOW_LT_1PCT",
    np.where(rs.notna() & (rs > 0.85), "HIGH_GT_85PCT", "")
)

# 6. Recompute sum check WITH sub-grade: (saleable + subgrade + reject) / ROM
sal = df["saleable_t_col2"].fillna(0)
subg = df["subgrade_qty_t_col2"].fillna(0)
rejf = df["reject_qty_t_col2"].fillna(0)
df["sal_plus_rej_to_rom"] = np.where((rom > 0) & df["saleable_t_col2"].notna(), (sal + rejf) / rom, np.nan)
df["sal_sub_rej_to_rom"] = np.where((rom > 0) & df["saleable_t_col2"].notna(), (sal + subg + rejf) / rom, np.nan)

# Save frozen labels_v1.csv and sync v3/v3_geo
for out in [C.FINAL / "labels_v1.csv", C.FINAL / "mine_fe_dataset_v3.csv", C.FINAL / "mine_fe_dataset_v3_geo.csv"]:
    try:
        df.to_csv(out, index=False)
        print("Saved:", out.name)
    except PermissionError:
        alt = out.with_name(out.stem + "_updated.csv")
        df.to_csv(alt, index=False)
        print(f"LOCKED ({out.name} open in Excel) -> saved {alt.name} instead")

print("\n=== FINALIZED labels_v1.csv SUMMARY ===")
print("rows (unique mine-years):", len(df), "| unique mines:", df.mine_id.nunique(), "| cv_groups:", df.cv_group_id.nunique())
print("reject_share_sorted (clean nonzero):", int(df.reject_share_sorted.notna().sum()), "rows from",
      df[df.reject_share_sorted.notna()].mine_id.nunique(), "mines")
print("fe_weighted_label:", int(df.fe_weighted_label.notna().sum()), "rows from",
      df[df.fe_weighted_label.notna()].mine_id.nunique(), "mines")
pit_lab = df[(df.spatial_tier == "TIER_A_PIT") & (df.reject_share_sorted.notna() | df.fe_weighted_label.notna())]
print("TIER_A_PIT + labelled:", len(pit_lab), "rows from", pit_lab.mine_id.nunique(), "mines")
pit_rs = df[(df.spatial_tier == "TIER_A_PIT") & df.reject_share_sorted.notna()]
print("TIER_A_PIT + reject_share_sorted:", len(pit_rs), "rows from", pit_rs.mine_id.nunique(), "mines")

old_ok = df["sal_plus_rej_to_rom"].between(0.9, 1.1).sum()
new_ok = df["sal_sub_rej_to_rom"].between(0.9, 1.1).sum()
print(f"Sum check in [0.9, 1.1]: without subgrade={old_ok}/{df.sal_plus_rej_to_rom.notna().sum()} | WITH subgrade={new_ok}/{df.sal_sub_rej_to_rom.notna().sum()}")
print("\nDual DMS vs UTM rows:", int(df.dms_utm_dist_km.notna().sum()))
print(df[df.dms_utm_dist_km.notna()][["report_id", "mine_name", "dms_lat", "dms_lon", "utm_lat", "utm_lon", "dms_utm_dist_km"]].to_string(index=False))
