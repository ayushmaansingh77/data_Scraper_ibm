import json, re, math
import config as C
from pyproj import Transformer

TF_45N = Transformer.from_crs("EPSG:32645", "EPSG:4326", always_xy=True)
TF_44N = Transformer.from_crs("EPSG:32644", "EPSG:4326", always_xy=True)

def haversine_km(lat1, lon1, lat2, lon2):
    R = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = math.radians(lat2 - lat1), math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * R * math.asin(math.sqrt(a))

def dms_to_dd(d, m, s):
    return round(float(d) + float(m) / 60.0 + float(s) / 3600.0, 6)

DMS_NUM = r"(\d{1,3})\s*[°º]\s*(\d{1,2})\s*['′’]{1,2}\s*(\d{1,2}(?:\.\d+)?)\s*[\"″”]{0,2}"
DMS_PAIR_1 = re.compile(r"N\s*" + DMS_NUM + r"[^0-9]{1,25}E\s*" + DMS_NUM, re.I)
DMS_PAIR_2 = re.compile(DMS_NUM + r"\s*N\b[^0-9]{1,35}" + DMS_NUM + r"\s*E\b", re.I)
DMS_PAIR_3 = re.compile(r"Lat(?:itude)?\s*[:\-]?\s*" + DMS_NUM + r".{1,35}(?:Lon|Log)(?:gitude)?\s*[:\-]?\s*" + DMS_NUM, re.I)

E_PAT = r"(?:\bE\s*[-:=]?\s*(\d{6}(?:\.\d+)?)\b|\b(\d{6}(?:\.\d+)?)\s*E\b)"
N_PAT = r"(?:\bN\s*[-:=]?\s*([12]\d{6}(?:\.\d+)?)\b|\b([12]\d{6}(?:\.\d+)?)\s*N\b)"
UTM_EN = re.compile(E_PAT + r"[^0-9\n]{1,30}" + N_PAT, re.I)
UTM_NE = re.compile(N_PAT + r"[^0-9\n]{1,30}" + E_PAT, re.I)

RIDS = ["RPT_0006", "RPT_0058", "RPT_0087", "RPT_0119", "RPT_0131", "RPT_0226"]
for rid in RIDS:
    d = json.loads((C.TEXT_DIR / f"{rid}.json").read_text(encoding="utf-8"))
    full = re.sub(r"\s+", " ", "\n".join(p["text"] for p in d["pages"]))
    print(f"=== {rid} ({d['filename']}) ===")
    dms_pts = []
    for pat in (DMS_PAIR_1, DMS_PAIR_2, DMS_PAIR_3):
        for m in pat.finditer(full):
            lat, lon = dms_to_dd(m.group(1), m.group(2), m.group(3)), dms_to_dd(m.group(4), m.group(5), m.group(6))
            if 15 <= lat <= 26 and 80 <= lon <= 90:
                dms_pts.append((lat, lon, full[max(0, m.start()-40):m.end()+20]))
    utm_pts = []
    for m in UTM_EN.finditer(full):
        e, n = float(m.group(1) or m.group(2)), float(m.group(3) or m.group(4))
        if 2_100_000 <= n <= 2_700_000 and 200_000 <= e <= 650_000:
            lon45, lat45 = TF_45N.transform(e, n)
            lon44, lat44 = TF_44N.transform(e, n)
            utm_pts.append((round(lat45, 6), round(lon45, 6), round(lat44, 6), round(lon44, 6), e, n, full[max(0, m.start()-40):m.end()+20]))
    for m in UTM_NE.finditer(full):
        n, e = float(m.group(1) or m.group(2)), float(m.group(3) or m.group(4))
        if 2_100_000 <= n <= 2_700_000 and 200_000 <= e <= 650_000:
            lon45, lat45 = TF_45N.transform(e, n)
            lon44, lat44 = TF_44N.transform(e, n)
            utm_pts.append((round(lat45, 6), round(lon45, 6), round(lat44, 6), round(lon44, 6), e, n, full[max(0, m.start()-40):m.end()+20]))

    print(f"  DMS points ({len(dms_pts)}):")
    for lat, lon, ctx in dms_pts[:4]:
        print(f"    ({lat}, {lon}) | {ctx[:90]}")
    print(f"  UTM points ({len(utm_pts)}):")
    for lat45, lon45, lat44, lon44, e, n, ctx in utm_pts[:4]:
        print(f"    45N=({lat45}, {lon45}) 44N=({lat44}, {lon44}) [E={e}, N={n}] | {ctx[:75]}")
    if dms_pts and utm_pts:
        dlat, dlon, _ = dms_pts[0]
        ulat, ulon, _, _, _, _, _ = utm_pts[0]
        dist = haversine_km(dlat, dlon, ulat, ulon)
        print(f"  -> Offset DMS[0] vs UTM_45N[0]: {dist:.2f} km (dLat={ulat-dlat:+.4f}, dLon={ulon-dlon:+.4f})")
        if len(dms_pts) >= 2 and len(utm_pts) >= 2:
            d_span = haversine_km(dms_pts[0][0], dms_pts[0][1], dms_pts[1][0], dms_pts[1][1])
            u_span = haversine_km(utm_pts[0][0], utm_pts[0][1], utm_pts[1][0], utm_pts[1][1])
            print(f"  -> Internal span: DMS[0..1]={d_span:.2f} km vs UTM[0..1]={u_span:.2f} km")
