import json, re
import numpy as np
import pandas as pd
import config as C

FY_PAT = re.compile(r"\b(20\d{2})\s*[-\u2013/]\s*(20\d{2}|\d{2})\b(?!-\d{2}\b)")

def parse_fy(m):
    y1 = int(m.group(1))
    y2_raw = m.group(2)
    y2 = int(y2_raw) if len(y2_raw) == 4 else (y1 // 100) * 100 + int(y2_raw)
    if y2 != y1 + 1 or not (2015 <= y1 <= 2027):
        return None
    return f"{y1}-{str(y2)[-2:]}"

def fy_start(fy):
    return int(fy[:4]) if fy and re.match(r"^20\d{2}-\d{2}$", str(fy)) else None

REVIEW_YEAR_PAT = re.compile(
    r"review\s+year\s+considered(?:\s+for\s+mcdr\s+inspection)?\s*[:\-]?\s*(20\d{2})\s*[-\u2013/]\s*(20\d{2}|\d{2})\b(?!-\d{2}\b)", re.I
)
HEADER_PAT = re.compile(
    r"(?<!Backlog of\s)(?:proposals?\s+for|actual\s+work(?:\s+done)?\s*(?:for|during)?|production\s+during|"
    r"review\s+of\s+working[^.]{0,40}|for\s+the\s+(?:financial\s+)?year|(?<!Backlog\sof\s)\bF\.?\s*Y\.?\b)\s*[:\-]?\s*"
    r"(20\d{2})\s*[-\u2013/]\s*(20\d{2}|\d{2})\b(?!-\d{2}\b)", re.I
)
HIST_PAT = re.compile(r"Year\s*[-\s:]*(20\d{2})\s*[-\u2013/]\s*(20\d{2}|\d{2})\b(?!-\d{2}\b)", re.I)

def extract_fy_for_report(rid, rep_year):
    f = C.TEXT_DIR / f"{rid}.json"
    if not f.exists():
        return "", ""
    d = json.loads(f.read_text(encoding="utf-8"))
    pages_txt = [re.sub(r"\s+", " ", pg["text"]) for pg in d["pages"]]
    first7 = " ".join(pages_txt[:7])
    rep_start = fy_start(rep_year) or 2099

    # 0. Explicit "Review year considered for MCDR Inspection : YYYY-YYYY"
    m_rev = REVIEW_YEAR_PAT.search(first7)
    if m_rev:
        fy = parse_fy(m_rev)
        if fy:
            return fy, "header"

    # 1. Explicit header / production during / FY phrases (skip "Backlog of F.Y.")
    hdr_cands = []
    for m in HEADER_PAT.finditer(" ".join(pages_txt)):
        ctx_pre = " ".join(pages_txt)[max(0, m.start()-20):m.start()].lower()
        if "backlog" in ctx_pre:
            continue
        y1 = int(m.group(1))
        y2_raw = m.group(2)
        y2 = int(y2_raw) if len(y2_raw) == 4 else (y1 // 100) * 100 + int(y2_raw)
        if y2 == y1 + 1 and 2015 <= y1 <= rep_start:
            hdr_cands.append(f"{y1}-{str(y2)[-2:]}")
    if hdr_cands:
        best = max(hdr_cands, key=lambda x: (hdr_cands.count(x), fy_start(x)))
        return best, "header"

    # 2. Production history table ("Year-2022-23") -> latest valid FY < reporting_year (or <= if only one)
    hist_cands = []
    for m in HIST_PAT.finditer(first7):
        y1 = int(m.group(1))
        y2_raw = m.group(2)
        y2 = int(y2_raw) if len(y2_raw) == 4 else (y1 // 100) * 100 + int(y2_raw)
        if y2 == y1 + 1 and 2015 <= y1 < rep_start:
            hist_cands.append(f"{y1}-{str(y2)[-2:]}")
    if hist_cands:
        best = max(hist_cands, key=fy_start)
        return best, "prod_history"

    # 3. Modal valid FY in first 7 pages (preferring < rep_start, breaking ties to latest FY)
    all_cands = []
    for m in FY_PAT.finditer(first7):
        fy = parse_fy(m)
        if fy and fy_start(fy) <= rep_start:
            all_cands.append(fy)
    if all_cands:
        best = max(all_cands, key=lambda x: (all_cands.count(x), fy_start(x)))
        return best, "text_modal"

    # 4. Fallback from inspection_date or reporting_year - 1
    if rep_start < 2099:
        y1 = rep_start - 1
        return f"{y1}-{str(y1+1)[-2:]}", "inspection_date_fallback"
    return "", ""

df = pd.read_csv(C.FINAL / "labels_v1.csv", dtype={"mine_id": str, "report_id": str})

fys, srcs = [], []
for r in df.itertuples():
    fy, src = extract_fy_for_report(r.report_id, r.reporting_year)
    fys.append(fy); srcs.append(src)

df["data_fy"] = fys
df["data_fy_source"] = srcs
df["fy_offset"] = [
    (fy_start(df.loc[i, "data_fy"]) - fy_start(df.loc[i, "reporting_year"]))
    if (fy_start(df.loc[i, "data_fy"]) and fy_start(df.loc[i, "reporting_year"])) else np.nan
    for i in df.index
]
df["s2_dry_season_window"] = [
    f"{fy_start(fy)}-11-01 to {fy_start(fy)+1}-03-31" if fy_start(fy) else ""
    for fy in df["data_fy"]
]

print("=== data_fy EXTRACTION SUMMARY ===")
print("data_fy_source:\n", df.data_fy_source.value_counts().to_string())
print("\nfy_offset (data_fy - reporting_year):\n", df.fy_offset.value_counts(dropna=False).sort_index().to_string())
print("\ndata_fy distribution:\n", df.data_fy.value_counts().sort_index().to_string())

# Check for (mine_id, data_fy) duplicates introduced by shifting reporting_year -> data_fy
dups = df[df.duplicated(["mine_id", "data_fy"], keep=False)].sort_values(["mine_id", "data_fy", "report_id"])
print(f"\n(mine_id, data_fy) duplicate rows: {len(dups)} ({dups.groupby(['mine_id', 'data_fy']).ngroups} pairs)")
if len(dups):
    print(dups[["report_id", "mine_id", "mine_name", "reporting_year", "data_fy", "data_fy_source", "rom_t_col2", "reject_share_sorted"]].head(12).to_string(index=False))

# Save intermediate check
for out in [C.FINAL / "labels_v1.csv", C.FINAL / "mine_fe_dataset_v3.csv", C.FINAL / "mine_fe_dataset_v3_geo.csv"]:
    df.to_csv(out, index=False)
print("\nSaved data_fy columns to labels_v1.csv, mine_fe_dataset_v3.csv, mine_fe_dataset_v3_geo.csv")
