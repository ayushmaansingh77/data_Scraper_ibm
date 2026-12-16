import pandas as pd, config as C
p = C.FINAL / "mine_fe_dataset.csv"
d = pd.read_csv(p)
code_state = {"ORI": "Odisha", "KAR": "Karnataka", "BHR": "Jharkhand", "JHK": "Jharkhand",
              "CHH": "Chhattisgarh", "GOA": "Goa", "MAH": "Maharashtra", "RAJ": "Rajasthan",
              "AND": "Andhra Pradesh", "AP": "Andhra Pradesh"}
c3 = d.ibm_mine_code.astype(str).str[2:5]
d["state"] = d.state.fillna(c3.map(code_state))
print(d.state.value_counts(dropna=False))
print("codes with no mapping:", sorted(c3[d.state.isna() & d.ibm_mine_code.notna()].unique()))
d.to_csv(p, index=False)
