import numpy as np
import pandas as pd
import config as C

v3 = pd.read_csv(C.FINAL / "mine_fe_dataset_v3.csv", dtype={"mine_id": str, "report_id": str})

# Flag reject_share_sorted outliers (< 1% or > 85%)
rs = v3["reject_share_sorted"]
v3["reject_outlier_flag"] = np.where(
    rs.notna() & (rs < 0.01), "LOW_LT_1PCT",
    np.where(rs.notna() & (rs > 0.85), "HIGH_GT_85PCT", "")
)

# Unit check: (saleable + reject) / ROM
v3["saleable_plus_reject_t"] = v3["saleable_t_col2"].fillna(0) + v3["reject_qty_t_col2"].fillna(0)
v3["sal_plus_rej_to_rom"] = np.where(v3["rom_t_col2"] > 0, v3["saleable_plus_reject_t"] / v3["rom_t_col2"], np.nan)

out_mask = v3["reject_outlier_flag"] != ""
audit_cols = [
    "report_id", "mine_id", "mine_name", "state", "reporting_year",
    "rom_t_col2", "saleable_t_col2", "reject_qty_t_col2", "subgrade_qty_t_col2",
    "sal_plus_rej_to_rom", "reject_share_sorted", "reject_outlier_flag",
    "s3_3b_text", "s3_3c_text", "s3_3d_text"
]
audit = v3.loc[out_mask, audit_cols].copy()
audit.to_csv(C.PROCESSED / "reject_share_audit.csv", index=False)

print(f"=== REJECT SHARE OUTLIER AUDIT ({len(audit)} rows) ===")
print(audit[["report_id", "mine_name", "reporting_year", "rom_t_col2", "saleable_t_col2",
             "reject_qty_t_col2", "sal_plus_rej_to_rom", "reject_share_sorted", "reject_outlier_flag"]].to_string(index=False))

# Save updated v3, v3_geo, and freeze labels_v1.csv
v3.to_csv(C.FINAL / "mine_fe_dataset_v3.csv", index=False)
v3.to_csv(C.FINAL / "mine_fe_dataset_v3_geo.csv", index=False)
labels_path = C.FINAL / "labels_v1.csv"
v3.to_csv(labels_path, index=False)

print(f"\n=== FROZEN {labels_path.name} ===")
print("rows (unique mine-years):", len(v3), "| unique mines:", v3.mine_id.nunique())
print("spatial_tier counts:\n", v3.spatial_tier.replace("", "NO_COORD").value_counts().to_string())
print("nearby_mine_flag (<500m) non-empty:", int((v3.nearby_mine_flag.fillna("") != "").sum()))
pit_labelled = v3[(v3.spatial_tier == "TIER_A_PIT") & (v3.reject_share_sorted.notna() | v3.fe_weighted_label.notna())]
print("TIER_A_PIT + (reject_share_sorted OR fe_weighted_label):", len(pit_labelled), "rows from", pit_labelled.mine_id.nunique(), "mines")
