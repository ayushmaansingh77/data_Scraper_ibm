import pandas as pd
from pathlib import Path

def show(path, n=3, cols=None):
    p = Path(path)
    print("=" * 70)
    print(path)
    if not p.exists():
        print("  MISSING"); return
    if p.stat().st_size == 0:
        print("  EMPTY (0 bytes)"); return
    try:
        d = pd.read_csv(p, dtype=str).fillna("")
    except Exception as e:
        print("  cannot read:", e); return
    print(f"  rows: {len(d)}")
    print("  columns:", list(d.columns))
    print(d[cols if cols else d.columns[:8]].head(n).to_string(max_colwidth=40))

show("ibm_mine_data/iron_registry.csv")
show("ibm_mine_data/mine_registry.csv")
show("ibm_mine_data/pdf_triage.csv")
show("ibm_mine_data/processed/report_registry.csv",
     cols=["report_id", "filename", "mine_name_hint", "ibm_code_candidates", "year_candidates",
           "mine_name_confirmed", "ibm_mine_code_confirmed", "reporting_year_confirmed", "state", "district"])
show("ibm_mine_data/processed/mine_registry.csv")
show("ibm_mine_data/processed/grade_observations.csv",
     cols=["report_id", "mine_id", "grade_original", "material_candidate", "source_page", "verification_status"])

p = Path("ibm_mine_data/processed/grade_observations.csv")
if p.exists() and p.stat().st_size:
    g = pd.read_csv(p, dtype=str).fillna("")
    print("=" * 70)
    print("verification_status counts:\n", g.verification_status.value_counts().to_string())
    print("reports with candidates left to review:", g[g.verification_status == "UNVERIFIED"].report_id.nunique())

print("=" * 70)
print("PDF count:", len(list(Path("ibm_mine_data/pdfs").rglob("*.pdf"))))
print("Scripts in project root:", sorted(f.name for f in Path(".").glob("*.py")))
