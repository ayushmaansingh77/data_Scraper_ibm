import shutil, subprocess, sys
import pandas as pd
import config as C

if C.MINE_REGISTRY2_CSV.exists():
    shutil.copy(C.MINE_REGISTRY2_CSV, C.PROCESSED / "mine_registry_backup.csv")
    C.MINE_REGISTRY2_CSV.unlink()

rr = pd.read_csv(C.REPORT_REGISTRY_CSV, dtype=str).fillna("")
rr["mine_id"] = ""
rr.to_csv(C.REPORT_REGISTRY_CSV, index=False)

subprocess.run([sys.executable, "step04_mine_registry.py"], check=True)

rr = pd.read_csv(C.REPORT_REGISTRY_CSV, dtype=str).fillna("")
mines = pd.read_csv(C.MINE_REGISTRY2_CSV, dtype=str).fillna("")
g = pd.read_csv(C.GRADE_OBS_CSV, dtype=str).fillna("")
rri = rr.set_index("report_id")
g["mine_id"] = g.report_id.map(rri.mine_id).fillna("")
g["reporting_year"] = g.report_id.map(rri.reporting_year_confirmed).fillna("")
g.to_csv(C.GRADE_OBS_CSV, index=False)

print("\nmines:", len(mines), "| matched by IBM code:", (mines.match_basis == "ibm_code").sum(),
      "| name only (need review):", (mines.match_basis == "name_only").sum())
print("IBM code prefixes (first 2 digits):\n", mines.ibm_mine_code.str[:2].value_counts().to_string())
print("\nname-only mines:")
print(mines[mines.match_basis == "name_only"][["mine_id", "mine_name"]].to_string(index=False))

unv = g[(g.verification_status == "UNVERIFIED") & (g.mine_id != "")]
print("\nrows with mine_id:", (g.mine_id != "").sum(), "of", len(g))
print("unverified rows ready for review:", len(unv), "from", unv.report_id.nunique(), "reports,", unv.mine_id.nunique(), "mines")
print("\nSAMPLE CANDIDATES")
for _, r in unv.sample(min(6, len(unv)), random_state=1).iterrows():
    print(f"- {r.report_id} p{r.source_page} | {r.grade_original!r} | {r.material_candidate or '?'}")
    print("   ", r.source_text[:250].replace("\n", " "))
