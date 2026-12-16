import json, re
import numpy as np
import pandas as pd
from pyproj import Transformer
import config as C

TF_45N = Transformer.from_crs("EPSG:32645", "EPSG:4326", always_xy=True)
TF_43N = Transformer.from_crs("EPSG:32643", "EPSG:4326", always_xy=True)

STATE_BBOX = {
    "Odisha":    (19.5, 24.0, 82.0, 87.8),
    "Jharkhand": (21.5, 25.5, 83.0, 87.8),
    "Karnataka": (12.0, 17.5, 74.0, 78.5),
}

PIT_KW = re.compile(r"\b2a\b|quarry|pit\b|development|bench|hill|working|mining\s+block|lease\s+area", re.I)
DUMP_KW = re.compile(r"\b2\.5\.1\b|dump|waste|\bob\b|top\s*soil|reject|sub-?grade|stack|backfill", re.I)

def dms_to_dd(d, m, s):
    return round(float(d) + float(m) / 60.0 + float(s) / 3600.0, 6)

# DMS patterns: "N22°03'59.26"- E86°07'42.56"" or "22°7'12.8''N ... 85°25'44.9"E" or "Lat:21°44'51.13" ... Log: 85°10'24.03""
DMS_NUM = r"(\d{1,3})\s*[°º]\s*(\d{1,2})\s*['′’]{1,2}\s*(\d{1,2}(?:\.\d+)?)\s*[\"″”]{0,2}"
DMS_PAIR_1 = re.compile(r"N\s*" + DMS_NUM + r"[^0-9]{1,25}E\s*" + DMS_NUM, re.I)
DMS_PAIR_2 = re.compile(DMS_NUM + r"\s*N\b[^0-9]{1,35}" + DMS_NUM + r"\s*E\b", re.I)
DMS_PAIR_3 = re.compile(r"Lat(?:itude)?\s*[:\-]?\s*" + DMS_NUM + r".{1,35}(?:Lon|Log)(?:gitude)?\s*[:\-]?\s*" + DMS_NUM, re.I)

# UTM patterns (prefix or suffix E/N, either order)
E_PAT = r"(?:\bE\s*[-:=]?\s*(\d{6}(?:\.\d+)?)\b|\b(\d{6}(?:\.\d+)?)\s*E\b)"
N_PAT = r"(?:\bN\s*[-:=]?\s*([12]\d{6}(?:\.\d+)?)\b|\b([12]\d{6}(?:\.\d+)?)\s*N\b)"
UTM_EN = re.compile(E_PAT + r"[^0-9\n]{1,30}" + N_PAT, re.I)
UTM_NE = re.compile(N_PAT + r"[^0-9\n]{1,30}" + E_PAT, re.I)
UTM_WORD = re.compile(r"Northing\s*[-:=]?\s*([12]\d{6}(?:\.\d+)?).{1,40}Easting\s*[-:=]?\s*(\d{6}(?:\.\d+)?)", re.I)

def classify_feature(ctx):
    is_pit = bool(PIT_KW.search(ctx))
    is_dump = bool(DUMP_KW.search(ctx))
    if is_pit and not is_dump:
        return "PIT"
    if is_dump and not is_pit:
        return "DUMP"
    if is_pit:
        return "PIT"
    return "UNKNOWN"

def convert_utm(e, n, state):
    # Pick UTM zone from Northing & State
    if 1_300_000 <= n <= 1_900_000 and 450_000 <= e <= 850_000:
        lon, lat = TF_43N.transform(e, n)
        zone = "43N"
    elif 2_100_000 <= n <= 2_800_000 and 200_000 <= e <= 650_000:
        lon, lat = TF_45N.transform(e, n)
        zone = "45N"
    else:
        return None
    if state in STATE_BBOX:
        lat_lo, lat_hi, lon_lo, lon_hi = STATE_BBOX[state]
        if not (lat_lo <= lat <= lat_hi and lon_lo <= lon <= lon_hi):
            return None
    return round(lat, 6), round(lon, 6), zone

def extract_coords_for_report(rid, state):
    f = C.TEXT_DIR / f"{rid}.json"
    if not f.exists():
        return None
    d = json.loads(f.read_text(encoding="utf-8"))
    full = re.sub(r"\s+", " ", "\n".join(pg["text"] for pg in d["pages"]))

    candidates = []  # (priority, lat, lon, coord_source, feature_type, utm_zone, utm_e, utm_n)

    # 1. DMS candidates
    for pat in (DMS_PAIR_1, DMS_PAIR_2, DMS_PAIR_3):
        for m in pat.finditer(full):
            lat = dms_to_dd(m.group(1), m.group(2), m.group(3))
            lon = dms_to_dd(m.group(4), m.group(5), m.group(6))
            if not (8.0 <= lat <= 35.0 and 68.0 <= lon <= 95.0):
                continue
            if state in STATE_BBOX:
                lat_lo, lat_hi, lon_lo, lon_hi = STATE_BBOX[state]
                if not (lat_lo <= lat <= lat_hi and lon_lo <= lon <= lon_hi):
                    continue
            ctx = full[max(0, m.start() - 100): m.start() + 30]
            feat = classify_feature(ctx)
            # DMS beats UTM when both exist (priority 0-2 vs 3-5); PIT beats UNKNOWN beats DUMP
            prio = 0 if feat == "PIT" else (1 if feat == "UNKNOWN" else 2)
            candidates.append((prio, lat, lon, "PDF_DMS", feat, "", np.nan, np.nan))

    # 2. UTM candidates
    for m in UTM_EN.finditer(full):
        e = float(m.group(1) or m.group(2))
        n = float(m.group(3) or m.group(4))
        res = convert_utm(e, n, state)
        if res:
            lat, lon, zone = res
            ctx = full[max(0, m.start() - 120): m.start() + 30]
            feat = classify_feature(ctx)
            prio = 3 if feat == "PIT" else (4 if feat == "UNKNOWN" else 5)
            candidates.append((prio, lat, lon, f"PDF_UTM_{zone}", feat, zone, e, n))

    for m in UTM_NE.finditer(full):
        n = float(m.group(1) or m.group(2))
        e = float(m.group(3) or m.group(4))
        res = convert_utm(e, n, state)
        if res:
            lat, lon, zone = res
            ctx = full[max(0, m.start() - 120): m.start() + 30]
            feat = classify_feature(ctx)
            prio = 3 if feat == "PIT" else (4 if feat == "UNKNOWN" else 5)
            candidates.append((prio, lat, lon, f"PDF_UTM_{zone}", feat, zone, e, n))

    for m in UTM_WORD.finditer(full):
        n, e = float(m.group(1)), float(m.group(2))
        res = convert_utm(e, n, state)
        if res:
            lat, lon, zone = res
            ctx = full[max(0, m.start() - 120): m.start() + 30]
            feat = classify_feature(ctx)
            prio = 3 if feat == "PIT" else (4 if feat == "UNKNOWN" else 5)
            candidates.append((prio, lat, lon, f"PDF_UTM_{zone}", feat, zone, e, n))

    if not candidates:
        return None
    candidates.sort(key=lambda x: x[0])
    _, lat, lon, src, feat, zone, e, n = candidates[0]
    return {"latitude": lat, "longitude": lon, "coord_source": src,
            "feature_type": feat, "utm_zone": zone, "utm_e": e, "utm_n": n}

v3_path = C.FINAL / "mine_fe_dataset_v3.csv"
df = pd.read_csv(v3_path, dtype={"mine_id": str, "report_id": str})

lats, lons, srcs, feats, zones, es, ns = [], [], [], [], [], [], []
for r in df.itertuples():
    st = str(r.state) if pd.notna(r.state) else ""
    res = extract_coords_for_report(r.report_id, st)
    if res:
        lats.append(res["latitude"]); lons.append(res["longitude"])
        srcs.append(res["coord_source"]); feats.append(res["feature_type"])
        zones.append(res["utm_zone"]); es.append(res["utm_e"]); ns.append(res["utm_n"])
    else:
        lats.append(np.nan); lons.append(np.nan)
        srcs.append(""); feats.append("")
        zones.append(""); es.append(np.nan); ns.append(np.nan)

df["latitude"] = lats
df["longitude"] = lons
df["coord_source"] = srcs
df["feature_type"] = feats
df["utm_zone"] = zones
df["utm_e"] = es
df["utm_n"] = ns
df["spatial_tier"] = np.where(df["feature_type"] == "PIT", "TIER_A_PIT",
                      np.where(df["feature_type"] != "", "TIER_B_NON_PIT", ""))

# Flag distinct mine_ids within <500m (review flag only, never auto-merge)
import math
def _hav_m(a1, o1, a2, o2):
    R = 6371000.0
    p1, p2 = math.radians(a1), math.radians(a2)
    a = math.sin(math.radians(a2-a1)/2)**2 + math.cos(p1)*math.cos(p2)*math.sin(math.radians(o2-o1)/2)**2
    return 2*R*math.asin(math.sqrt(a))

m_coords = df[df["latitude"].notna()].groupby("mine_id")[["latitude", "longitude"]].first()
near_map = {}
mids = list(m_coords.index)
for i, m1 in enumerate(mids):
    la1, lo1 = m_coords.loc[m1, "latitude"], m_coords.loc[m1, "longitude"]
    for m2 in mids[i+1:]:
        la2, lo2 = m_coords.loc[m2, "latitude"], m_coords.loc[m2, "longitude"]
        if abs(la1 - la2) < 0.01 and abs(lo1 - lo2) < 0.01:
            dist = _hav_m(la1, lo1, la2, lo2)
            if dist < 500:
                near_map.setdefault(m1, []).append(f"{m2}({dist:.0f}m)")
                near_map.setdefault(m2, []).append(f"{m1}({dist:.0f}m)")
df["nearby_mine_flag"] = df["mine_id"].map(lambda m: ";".join(near_map.get(m, [])))

try:
    df.to_csv(v3_path, index=False)
    print("Updated:", v3_path)
except PermissionError:
    alt_path = C.FINAL / "mine_fe_dataset_v3_geo.csv"
    df.to_csv(alt_path, index=False)
    print(f"WARNING: {v3_path.name} is open/locked; saved to {alt_path} instead (close Excel and re-run to update {v3_path.name}).")

# Also update mine_registry.csv with the best coordinate per mine (PIT preferred)
mines = pd.read_csv(C.MINE_REGISTRY2_CSV, dtype=str).fillna("").set_index("mine_id")
located = df[df["latitude"].notna()].copy()
located["_fp"] = located["feature_type"].map({"PIT": 0, "UNKNOWN": 1, "DUMP": 2}).fillna(3)
best_per_mine = located.sort_values(["mine_id", "_fp", "reporting_year"]).drop_duplicates("mine_id", keep="first").set_index("mine_id")
for col in ["latitude", "longitude", "coord_source", "feature_type"]:
    mines[col] = mines.index.to_series().map(best_per_mine[col].astype(str) if col in best_per_mine else pd.Series(dtype=str)).fillna(mines.get(col, ""))
mines.reset_index().to_csv(C.MINE_REGISTRY2_CSV, index=False)

print("=== PDF COORDINATE EXTRACTION SUMMARY ===")
print("v3 rows with coordinates:", int(df.latitude.notna().sum()), "of", len(df),
      f"({100*df.latitude.notna().mean():.1f}%)")
print("unique mines with coordinates:", df[df.latitude.notna()].mine_id.nunique(), "of", df.mine_id.nunique())
print("\nBy coord_source:\n", df[df.coord_source != ""].coord_source.value_counts().to_string())
print("\nBy feature_type:\n", df[df.feature_type != ""].feature_type.value_counts().to_string())
print("\nBy state:\n", df[df.latitude.notna()].state.value_counts().to_string())
print("\nSample rows:")
print(df[df.latitude.notna()][["mine_id", "mine_name", "state", "reporting_year", "latitude", "longitude", "coord_source", "feature_type"]].head(12).to_string(index=False))
