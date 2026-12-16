import sys
import pandas as pd
import config as C

df = pd.read_csv(C.GRADE_OBS_CSV, dtype=str).fillna("")
rid = sys.argv[1] if len(sys.argv) > 1 else df.report_id.iloc[0]
sub = df[df.report_id == rid]
print(f"{rid}: {len(sub)} candidates, file: {sub.source_pdf.iloc[0] if len(sub) else '-'}\n")
for i, r in sub.iterrows():
    print(f"[row {i+2}] page {r.source_page} | {r.source_item} | {r.grade_original} | material: {r.material_candidate or '?'} | flag: {r.review_flag or '-'}")
    print("   ", r.source_text[:300], "\n")
