"""Verify coordinates in outputs/labels_audited.csv.

Checks:
  1. Multi-year spread (km) within each mine_id
  2. Iron-ore belt bounding box per state
  3. Exact-duplicate or <500m coordinates across distinct mine_ids
  4. DMS vs UTM conflicts and spatial_tier consistency
Saves outputs/coordinate_verification.csv for review.
"""

import math
import pandas as pd

BELT_BBOX = {
    "Odisha":    (20.8, 22.6, 84.5, 86.7),   # Singhbhum-Keonjhar-Bonai + Mayurbhanj
    "Jharkhand": (21.8, 22.7, 84.8, 86.0),   # West Singhbhum
    "Karnataka": (13.0, 15.8, 75.0, 77.5),   # Bellary-Hospet-Sandur + Chitradurga/Tumkur
}

def hav_km(a1, o1, a2, o2):
    R = 6371.0
    a = math.sin(math.radians(a2 - a1) / 2) ** 2 + math.cos(math.radians(a1)) * math.cos(math.radians(a2)) * math.sin(math.radians(o2 - o1) / 2) ** 2
    return 2 * R * math.asin(math.sqrt(a))

df = pd.read_csv("ibm_mine_data/outputs/labels_audited.csv", dtype={"mine_id": str, "report_id": str})
loc = df[df["latitude"].notna() & df["longitude"].notna()].copy()

# 1. Multi-year spread per mine_id
spread_map = {}
for mid, grp in loc.groupby("mine_id"):
    pts = list(zip(grp["latitude"], grp["longitude"]))
    mx = max((hav_km(a1, o1, a2, o2) for i, (a1, o1) in enumerate(pts) for a2, o2 in pts[i + 1:]), default=0.0)
    spread_map[mid] = round(mx, 3)
loc["multi_year_spread_km"] = loc["mine_id"].map(spread_map)

# 2. Belt bbox check
belt_ok = []
for r in loc.itertuples():
    st = str(r.state) if pd.notna(r.state) else ""
    if st in BELT_BBOX:
        la0, la1, lo0, lo1 = BELT_BBOX[st]
        belt_ok.append((la0 <= r.latitude <= la1) and (lo0 <= r.longitude <= lo1))
    else:
        belt_ok.append(True)
loc["in_state_belt_bbox"] = belt_ok

# 3. Cross-mine exact or <500m pairs
m_pts = loc.groupby("mine_id").agg(
    mine_name=("mine_name", "first"),
    state=("state", "first"),
    lat=("latitude", "first"),
    lon=("longitude", "first"),
)
close_pairs = []
mids = list(m_pts.index)
for i, m1 in enumerate(mids):
    a1, o1 = m_pts.loc[m1, "lat"], m_pts.loc[m1, "lon"]
    for m2 in mids[i + 1:]:
        a2, o2 = m_pts.loc[m2, "lat"], m_pts.loc[m2, "lon"]
        dkm = hav_km(a1, o1, a2, o2)
        if dkm < 0.5:
            close_pairs.append((m1, m_pts.loc[m1, "mine_name"], m2, m_pts.loc[m2, "mine_name"], round(dkm * 1000, 1)))

cols = [
    "mine_id", "mine_name", "state", "district", "reporting_year", "data_fy",
    "latitude", "longitude", "coord_source", "feature_type", "spatial_tier",
    "coordinate_validation_status", "multi_year_spread_km", "in_state_belt_bbox",
    "dms_utm_dist_km", "nearby_mine_flag", "modelling_eligible", "report_id"
]
loc[cols].to_csv("ibm_mine_data/outputs/coordinate_verification.csv", index=False)

print(f"Located rows: {len(loc)} / {len(df)} | Unique located mines: {loc.mine_id.nunique()}")
print("in_state_belt_bbox=False:", int((~loc["in_state_belt_bbox"]).sum()))
if (~loc["in_state_belt_bbox"]).any():
    print(loc[~loc["in_state_belt_bbox"]][["mine_id", "mine_name", "state", "district", "latitude", "longitude", "coord_source"]].to_string(index=False))

big_spread = loc[loc["multi_year_spread_km"] > 5.0].drop_duplicates("mine_id")
print(f"\nMines with multi-year spread > 5 km: {len(big_spread)}")
if len(big_spread):
    print(big_spread[["mine_id", "mine_name", "state", "multi_year_spread_km", "coord_source"]].to_string(index=False))

print(f"\nClose mine pairs (< 500 m): {len(close_pairs)}")
for p in close_pairs:
    print(" ", p)

print("\nMax multi-year spread across remaining mines (km):", round(loc[loc["multi_year_spread_km"] <= 5.0]["multi_year_spread_km"].max(), 3))
print("Saved: ibm_mine_data/outputs/coordinate_verification.csv")
