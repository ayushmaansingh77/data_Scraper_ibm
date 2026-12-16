import pandas as pd, config as C

g = pd.read_csv(C.GRADE_OBS_CSV, dtype=str).fillna("")
BASIS = {"a": "Annual", "c": "Cumulative", "h": "Historical"}
TYPE = {"a": "Actual", "p": "Proposed", "h": "Historical"}

todo = g[(g.verification_status == "UNVERIFIED") & (g.mine_id != "")].copy()
todo["prio"] = (todo.material_candidate != "") & (~todo.material_candidate.str.contains(";"))
todo = todo.sort_values(["prio", "report_id", "source_page"], ascending=[False, True, True])
print(len(todo), "rows to review (q to quit)\n")

for i, r in todo.iterrows():
    print("=" * 80)
    print(f"{r.report_id} | {r.source_pdf} | page {r.source_page} | section {r.source_item}")
    print(f"VALUE: {r.grade_original}   material guess: {r.material_candidate or '?'}   flag: {r.review_flag or '-'}")
    print(f"TEXT: {r.source_text}\n")
    a = input("[v]erify  [r]eject  [s]kip  [q]uit > ").strip().lower()
    if a == "q":
        break
    if a == "r":
        g.loc[i, "verification_status"] = "REJECTED"
    elif a == "v":
        default = r.material_candidate if ";" not in r.material_candidate else ""
        mat = input(f"material_type [{default}] > ").strip() or default
        basis = BASIS.get(input("basis: [a]nnual [c]umulative [h]istorical > ").strip().lower(), "")
        typ = TYPE.get(input("type: [a]ctual [p]roposed [h]istorical > ").strip().lower(), "")
        elig = input("use for modelling? [y/n] > ").strip().lower() == "y"
        g.loc[i, ["material_type", "grade_basis", "observation_type"]] = [mat, basis, typ]
        g.loc[i, "verification_status"] = "VERIFIED"
        g.loc[i, "modelling_eligibility"] = "YES" if elig else "NO"
    g.to_csv(C.GRADE_OBS_CSV, index=False)

print(g.verification_status.value_counts())
