import pandas as pd
from sklearn.model_selection import GroupKFold, cross_val_predict
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import r2_score, mean_absolute_error
import config as C

df = pd.read_csv(C.MODEL_CSV)
X = [f"F{i}_{s}" for i in range(1, 5) for s in ("median", "P10", "P90")]
df = df.dropna(subset=X)
df["y"] = df.grade_value.fillna((df.grade_min + df.grade_max) / 2)
k = min(5, df.mine_id.nunique())
pred = cross_val_predict(RandomForestRegressor(300, random_state=0), df[X], df.y, groups=df.mine_id, cv=GroupKFold(k))
print(f"R2={r2_score(df.y, pred):.3f}  MAE={mean_absolute_error(df.y, pred):.2f} %Fe")
