import pandas as pd
import config as C

g = pd.read_csv(C.VERIFIED_CSV, dtype=str)
s = pd.read_csv(C.SPECTRAL_CSV, dtype={"mine_id": str})
m = g.merge(s, on="mine_id", how="inner")

def fy(y):
    a = int(str(y)[:4]); return pd.Timestamp(a, 4, 1), pd.Timestamp(a + 1, 3, 31)

flags = []
for _, r in m.iterrows():
    d = pd.to_datetime(r["imagery_date"], errors="coerce"); w = []
    try:
        lo, hi = fy(r["reporting_year"])
        if pd.isna(d) or not lo <= d <= hi: w.append("imagery_outside_reporting_year")
    except ValueError:
        w.append("year_unparsed")
    if r["material_type"].lower() not in ("rom", "run of mine", "ore"): w.append("material_may_not_match_mine_wide_spectra")
    flags.append(";".join(w))
m["join_warnings"] = flags
m.to_csv(C.MODEL_CSV, index=False)
print(len(m), "rows |", m.mine_id.nunique(), "unique mines")
