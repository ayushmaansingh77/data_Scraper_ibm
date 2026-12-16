import json, re
import pandas as pd
import config as C

rr = pd.read_csv(C.REPORT_REGISTRY_CSV, dtype=str).fillna("")
tri = pd.read_csv(C.TRIAGE2_CSV).set_index("report_id")

doc_types = []
for r in rr.itertuples():
    rid = r.report_id
    if tri.loc[rid, "likely_scanned"]:
        doc_types.append("SCANNED")
        continue
    f = C.TEXT_DIR / f"{rid}.json"
    d = json.loads(f.read_text(encoding="utf-8"))
    p12 = re.sub(r"\s+", " ", " ".join(pg["text"] for pg in d["pages"][:2])).lower()
    full = re.sub(r"\s+", " ", "\n".join(pg["text"] for pg in d["pages"])).lower()
    if re.search(r"mcdr\s+inspection\s+(?:report|format)|inspection\s+report|part-?i\s*:\s*general", p12):
        doc_types.append("INSPECTION_REPORT")
    elif re.search(r"violation\s+notice\s+letter|show\s*cause", p12):
        doc_types.append("VIOLATION_NOTICE")
    elif ("indian bureau of mines" in p12 or "mcdr-" in p12) and ("mine code" in p12 or "3b" in full):
        doc_types.append("INSPECTION_REPORT")
    elif "violation" in p12:
        doc_types.append("VIOLATION_NOTICE")
    else:
        doc_types.append("OTHER")

rr["doc_type"] = doc_types
rr.to_csv(C.REPORT_REGISTRY_CSV, index=False)
print("doc_type counts:")
print(rr.doc_type.value_counts().to_string())
print("\nExcluded (non-inspection, non-scanned):")
print(rr[rr.doc_type.isin(["VIOLATION_NOTICE", "OTHER"])][["report_id", "filename", "doc_type"]].to_string(index=False))
