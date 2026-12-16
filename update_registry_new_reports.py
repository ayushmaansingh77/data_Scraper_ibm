import re, json
import pandas as pd
import config as C

CODE = re.compile(r"\b\d{2}[A-Z]{3}\d{5}\b")
FY   = re.compile(r"\b(20\d{2})\s*[-\u2013/]\s*(\d{2}|20\d{2})\b")
NAME = re.compile(r"name\s+of\s+(?:the\s+)?mine\s*[:\-]?\s*([^\n]{3,80})", re.I)

def top(xs, k=5):
    return ";".join(pd.Series(xs).value_counts().head(k).index) if xs else ""

ids = pd.read_csv(C.IDS_CSV, dtype=str).fillna("")
rr = pd.read_csv(C.REPORT_REGISTRY_CSV, dtype=str).fillna("")
known_rids = set(rr["report_id"])

# Load any scraped metadata CSVs in data/processed/scraped_*.csv
scraped_frames = [pd.read_csv(p, dtype=str).fillna("") for p in C.PROCESSED.glob("scraped_*.csv")]
scraped = pd.concat(scraped_frames, ignore_index=True).drop_duplicates("local_pdf").set_index("local_pdf") if scraped_frames else pd.DataFrame()

new_rows = []
for r in ids.itertuples():
    if r.report_id in known_rids:
        continue
    f = C.TEXT_DIR / f"{r.report_id}.json"
    if not f.exists():
        continue
    d = json.loads(f.read_text(encoding="utf-8"))
    full = "\n".join(p["text"] for p in d["pages"]); low = full.lower()
    codes = CODE.findall(full)
    uniq_codes = set(codes)
    names = NAME.findall(full)
    iron = sum(low.count(k) for k in ("iron ore", "hematite", "magnetite", "% fe", "fe grade"))

    meta = scraped.loc[r.filename] if (len(scraped) and r.filename in scraped.index) else {}
    mine_name = str(meta.get("mine_name_raw", "")).strip() or (names[0].strip() if names else "")
    if not mine_name:
        m = re.match(r"^\d{4}-\d{2}_[a-z]+_p\d+_(.+?)_*[0-9a-f]{6}\.pdf$", r.filename, re.I)
        mine_name = m.group(1).replace("_", " ").strip().title() if m else ""
    yr_m = re.match(r"^(\d{4}-\d{2})_", r.filename)
    yr = yr_m.group(1) if yr_m else ""

    row = {col: "" for col in rr.columns}
    row.update({
        "report_id": r.report_id,
        "filename": r.filename,
        "ibm_code_candidates": top(codes),
        "year_candidates": top([f"{a}-{b[-2:]}" for a, b in FY.findall(full)]),
        "mine_name_hint": names[0].strip() if names else "",
        "iron_ore_score": str(iron),
        "is_mcdr_candidate": str("mcdr" in low or "mineral conservation and development" in low),
        "mine_name_confirmed": mine_name,
        "reporting_year_confirmed": yr,
        "ibm_mine_code_confirmed": next(iter(uniq_codes)) if len(uniq_codes) == 1 else "",
        "state": str(meta.get("state", "")).strip().title(),
        "district": str(meta.get("district", "")).strip().title(),
        "owner": str(meta.get("owner", "")).strip(),
        "inspection_date": str(meta.get("inspection_date", "")).strip(),
        "iron_ore_candidate": "True",
        "classification_status": "FROM_TRACKER" if len(meta) else "NAME_FROM_FILENAME_CHECK",
    })
    new_rows.append(row)

if new_rows:
    rr = pd.concat([rr, pd.DataFrame(new_rows, columns=rr.columns)], ignore_index=True)
    rr.to_csv(C.REPORT_REGISTRY_CSV, index=False)
print(f"Added {len(new_rows)} new reports -> total {len(rr)} in {C.REPORT_REGISTRY_CSV}")
