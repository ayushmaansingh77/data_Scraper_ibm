import re, json
import numpy as np
import pymupdf
import pandas as pd
import config as C

rr = pd.read_csv(C.REPORT_REGISTRY_CSV, dtype=str).fillna("").set_index("report_id")
ids = pd.read_csv(C.IDS_CSV, dtype=str).fillna("").set_index("report_id")

def parse_9e_qty(seg):
    low = seg.lower()
    if re.search(r"\bnil\b|\bnot\s+applicable\b|\bno\s+mineral\s+reject", low) and not re.search(r"\d", seg.replace("9e", "")):
        return 0.0
    m = re.search(r"(?:mr\s*quantity|quantity|reject\s*generation)\s*[-:=]?\s*([\d,]+(?:\.\d+)?)", seg, re.I)
    if m:
        return float(m.group(1).replace(",", ""))
    m = re.search(r"([\d,]+(?:\.\d+)?)\s*(?:MT|tonnes?|t)\b", seg, re.I)
    if m:
        return float(m.group(1).replace(",", ""))
    return np.nan

def extract_9e_table(pdf_path):
    doc = pymupdf.open(pdf_path)
    for pno, pg in enumerate(doc, 1):
        if not re.search(r"\b9e\b", pg.get_text("text")):
            continue
        for tab in pg.find_tables().tables:
            cur, acc = False, []
            for row in tab.extract():
                cells = [re.sub(r"\s+", " ", (c or "").strip()) for c in row]
                c0 = cells[0] if cells else ""
                if re.match(r"^9e$", c0, re.I):
                    cur = True
                    acc = [cells]
                elif cur and c0 == "":
                    acc.append(cells)
                elif cur:
                    joined = " ".join(" ".join(c for c in col if c).strip() for col in zip(*acc))
                    return re.sub(r"\s+", " ", joined), pno
            if cur:
                joined = " ".join(" ".join(c for c in col if c).strip() for col in zip(*acc))
                return re.sub(r"\s+", " ", joined), pno
    return "", ""

def dms_to_dd(deg, mins, secs):
    return round(float(deg) + float(mins) / 60.0 + float(secs) / 3600.0, 6)

DMS_LAT = re.compile(r"(\d{1,2})\s*[°º]\s*(\d{1,2})\s*['′’]\s*(\d{1,2}(?:\.\d+)?)\s*[\"″”]?\s*N\b", re.I)
DMS_LON = re.compile(r"(\d{2,3})\s*[°º]\s*(\d{1,2})\s*['′’]\s*(\d{1,2}(?:\.\d+)?)\s*[\"″”]?\s*E\b", re.I)
DEC_LAT = re.compile(r"lat(?:itude)?\s*[:=\-]?\s*(1\d|2\d\.\d{3,})", re.I)
DEC_LON = re.compile(r"lon(?:gitude)?\s*[:=\-]?\s*([789]\d\.\d{3,})", re.I)

LEASE_AREA = re.compile(r"(?:mining\s+lease\s+area|total\s+lease\s+area|lease\s+area|ml\s+area)\s*[:=\-]?\s*(\d[\d,]*(?:\.\d+)?)\s*(?:ha|hectare|hectares)?", re.I)
PIT_AREA = re.compile(r"(?:pit\s+area|quarry\s+area|broken\s+area|area\s+under\s+mining|excavated\s+area)\s*[:=\-]?\s*(\d[\d,]*(?:\.\d+)?)\s*(?:ha|hectare|hectares)", re.I)
DISTRICT_RE = re.compile(r"\bDistrict\s*[:\-]?\s*([A-Za-z][A-Za-z\s\(\)\-]{2,35}?)(?=\s+(?:State|Pin|Taluka|Tehsil|Village|Mine|Category|Type|\(|$))", re.I)
UTM_RE = re.compile(r"\bN\s*[-:]?\s*(2\d{6})\b[\s,;]*\bE\s*[-:]?\s*(\d{6})\b", re.I)

rows = []
for f in sorted(C.TEXT_DIR.glob("RPT_*.json")):
    d = json.loads(f.read_text(encoding="utf-8"))
    rid = d["report_id"]
    if rid in rr.index and rr.loc[rid].get("doc_type", "") in ("VIOLATION_NOTICE", "SCANNED"):
        continue
    full = "\n".join(pg["text"] for pg in d["pages"])
    full_1line = re.sub(r"\s+", " ", full)

    # 9e extraction
    s9e_text, s9e_page, s9e_qty = "", "", np.nan
    for pg in d["pages"]:
        t = re.sub(r"\s+", " ", pg["text"])
        m = re.search(r"(?<![\w.])9e\s+(?=[A-Za-z])([\s\S]{0,450})", t)
        if m:
            seg = m.group(0)
            seg = re.split(r"\b9[f-z]\s+(?=[A-Z])", seg)[0].strip()
            s9e_text, s9e_page = seg[:250], pg["page"]
            s9e_qty = parse_9e_qty(seg)
            break
    if not s9e_text and re.search(r"\b9e\b", full_1line):
        seg, pno = extract_9e_table(C.PDF_DIR / ids.loc[rid, "relative_path"])
        if seg:
            s9e_text, s9e_page = seg[:250], pno
            s9e_qty = parse_9e_qty(seg)

    # Geo & area extraction
    lat, lon = np.nan, np.nan
    mlat = DMS_LAT.search(full_1line)
    mlon = DMS_LON.search(full_1line)
    if mlat and mlon:
        lat = dms_to_dd(mlat.group(1), mlat.group(2), mlat.group(3))
        lon = dms_to_dd(mlon.group(1), mlon.group(2), mlon.group(3))
    else:
        dlat = DEC_LAT.search(full_1line)
        dlon = DEC_LON.search(full_1line)
        if dlat and dlon:
            lat, lon = float(dlat.group(1)), float(dlon.group(1))

    mla = LEASE_AREA.search(full_1line)
    mpa = PIT_AREA.search(full_1line)
    lease_ha = float(mla.group(1).replace(",", "")) if mla else np.nan
    pit_ha = float(mpa.group(1).replace(",", "")) if mpa else np.nan

    p12_1line = re.sub(r"\s+", " ", " ".join(pg["text"] for pg in d["pages"][:3]))
    mdist = DISTRICT_RE.search(p12_1line)
    district_pdf = mdist.group(1).strip(" :-").title() if mdist else ""
    mutm = UTM_RE.search(full_1line)
    utm_n = mutm.group(1) if mutm else ""
    utm_e = mutm.group(2) if mutm else ""

    rows.append({
        "report_id": rid,
        "s9e_page": s9e_page,
        "s9e_text": s9e_text,
        "mr_qty_9e_t": s9e_qty,
        "district_pdf": district_pdf,
        "latitude_pdf": lat,
        "longitude_pdf": lon,
        "utm_n": utm_n,
        "utm_e": utm_e,
        "lease_area_ha": lease_ha,
        "pit_area_ha": pit_ha,
    })

out = pd.DataFrame(rows)
out.to_csv(C.PROCESSED / "section9_and_geo.csv", index=False)
print("section9_and_geo rows:", len(out))
print("  9e text found:", (out.s9e_text != "").sum(), "| 9e qty parsed:", out.mr_qty_9e_t.notna().sum())
print("  coords found in PDF:", out.latitude_pdf.notna().sum())
print("  lease_area_ha found:", out.lease_area_ha.notna().sum(), "| pit_area_ha found:", out.pit_area_ha.notna().sum())
