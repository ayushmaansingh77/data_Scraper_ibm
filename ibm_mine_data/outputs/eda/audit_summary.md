# IBM MCDR Iron Ore Dataset — Research Audit Report

**Source dataset:** `data/final/labels_v1.csv` (read-only input; 220 mine-year observations, 91 columns)  
**Audit outputs:** `outputs/labels_audited.csv`, `outputs/module_c_labels.csv`, `outputs/module_c_labels_with_classes.csv`, `outputs/mine_identity_review.csv`

> **Verification Distinction:** All counts and statuses below reflect **automated programmatic validation** unless explicitly noted as PDF-verified during earlier outlier audits (`RPT_0116`, `RPT_0098`, `RPT_0109`, `RPT_0245`, `RPT_0132`, `RPT_0241`, `RPT_0150`). Records flagged `PENDING` or `VERIFIED` by automated rules still require visual/QGIS confirmation of pit polygons before final publication.

---

## 1. Dataset Overview
- **Total observations (mine-years):** `220`
- **Unique mines (`mine_id`):** `131`
- **Unique `(mine_id, reporting_year)`:** `220` (`0` duplicates)
- **Unique `(mine_id, data_fy)`:** `220` (`0` duplicates)
- **Mines with `>= 2` reporting years:** `68`
- **Reporting year (IBM listing page) distribution:** `2022-23` (`66`), `2023-24` (`25`), `2024-25` (`91`), `2025-26` (`38`)
- **Actual production financial year (`data_fy`) distribution:** `2020-21` (`4`), `2021-22` (`56`), `2022-23` (`31`), `2023-24` (`90`), `2024-25` (`39`) — in 95% of reports (`209 / 220`), `data_fy` is 1 year earlier than `reporting_year`.

---

## 2. Label Availability
- **Label-eligible observations (`label_modelling_eligible == True`):** `75` mine-year observations across **`51` unique mines** (clean, nonzero `reject_share_sorted` with valid positive ROM).
- **Primary Module C modelling-eligible observations (`modelling_eligible == True`, i.e., valid `reject_share_sorted` + `TIER_A_PIT` coordinates):** `40` mine-year observations across **`27` unique mines**.
- **Weighted Fe (`fe_weighted_label`):** `44` observations across `36` unique mines.
- **Point Fe (`fe_point_label`, reject/subgrade only):** `14` observations across `10` unique mines (kept strictly separate from bulk `WEIGHTED_CLASS_MEAN`).

---

## 3. Reject-Share Validation
Recalculated `reject_share_calculated = reject_qty_t_col2 / rom_t_col2` and compared against `reject_share_sorted`:
- **`VERIFIED` (automated exact match `|diff| <= 1e-6`):** `75`
- **`MISSING_ORIGINAL_LABEL`:** `89` (primarily `reject_qty_t_col2 == 0` non-sorting / `Nil` reports, which are intentionally excluded from `reject_share_sorted`, plus flagged unit/closure rows)
- **`MISSING_ROM`:** `21`
- **`INVALID_ROM` (non-positive or non-working):** `19`
- **`MISSING_REJECT` (never assumed zero):** `16`
- **`MISMATCH`:** `0`

### Tercile Quality Classes (`scripts/create_quality_classes.py`)
Computed on the `75` label-eligible (`51` unique mines) mine-year observations (`tied_cutpoints = False`):
- **Thresholds:** `q33 = 0.0627`, `q67 = 0.2105`
- **All label-eligible (`n = 75`, `51` mines):**
  - `High` (`<= 0.0627`): `25` obs (`21` unique mines; Odisha `24`, Jharkhand `1`)
  - `Medium` (`0.0627–0.2105`): `25` obs (`22` unique mines; Odisha `25`)
  - `Low` (`> 0.2105`): `25` obs (`20` unique mines; Odisha `24`, Karnataka `1`)
- **Satellite + label `modelling_eligible` subset (`n = 40`, `27` mines):**
  - `High`: `15` obs (`12` mines), `Medium`: `14` obs (`11` mines), `Low`: `11` obs (`10` mines)

---

## 4. Quantity Consistency
Diagnostic closure `(saleable_t_col2 + reject_qty_t_col2) / rom_t_col2`:
- **`VERIFIED`:** `128`
- **`NOT_AVAILABLE` (missing ROM or reject):** `37`
- **`PENDING` (unusual closure `< 0.85` or `> 1.15`, or `qty_quality_flag` set):** `28`
- **`EXCLUDED` (zero/negative ROM, `NON_WORKING_MINE`, or `reject > ROM`):** `27`

---

## 5. Weighted Fe Availability & Reliability
- **`fe_weighted_label` rows:** `44` (`36` unique mines).
- **Mathematical reproducibility against `data/processed/section7_class_quantities.csv`:** **`44 / 44` (`100%`) reproduced** (`0` mismatches).
- **Fe validation status:** `VERIFIED` (`16`, where `class_sum_flag == "OK"`), `PENDING` (`37`, including weighted Fe with `LT_10_PCT_ROM` / `GT_115_PCT_ROM` / `NO_ROM_FOR_CHECK` or point-only `REJECT_POINT` / `SUBGRADE_POINT`), `NOT_AVAILABLE` (`167`).
- Weighted Fe is derived from declared grade-bracket midpoints and tonnage weights, not direct chemical assays; it is kept separate from `reject_share` and `fe_point_label`.

---

## 6. Missingness (Observation Level vs. Mine Level)
From `outputs/eda/missingness_summary.csv`:

| Column | Obs Present (`n=220`) | Obs Missing % | Mines Present (`n=131`) | Mines Missing % |
|---|---:|---:|---:|---:|
| `mine_id`, `mine_name`, `reporting_year`, `data_fy` | 220 | 0.00% | 131 | 0.00% |
| `ibm_mine_code` | 211 | 4.09% | 122 | 6.87% |
| `state` | 213 | 3.18% | 124 | 5.34% |
| `rom_t_col2` | 199 | 9.55% | 119 | 9.16% |
| `reject_qty_t_col2` | 194 | 11.82% | 119 | 9.16% |
| `saleable_t_col2` | 126 | 42.73% | 83 | 36.64% |
| `reject_share_sorted` | 75 | 65.91% | 51 | 61.07% |
| `fe_weighted_label` | 44 | 80.00% | 36 | 72.52% |
| `latitude` / `longitude` / `spatial_tier` | 124 | 43.64% | 78 | 40.46% |
| `lease_area_ha` | 126 | 42.73% | 94 | 28.24% |
| `pit_area_ha` | 28 | 87.27% | 26 | 80.15% |

---

## 7. Geographic Distribution
- **By State (`n = 220`):** Odisha (`145`), Karnataka (`53`), Jharkhand (`15`), `MISSING` (`7`).
- **By IBM Regional Office:** Bhubaneswar (`152`), Bengalore (`53`), Ranchi (`15`).
- **Sorting (`reject_share_sorted`) concentration:** `73 / 75` observations are in Odisha (`73`), with `1` in Jharkhand and `1` in Karnataka—reflecting that Karnataka mines predominantly report `0` / `Nil` mineral rejects (`saleable ≈ ROM`).

---

## 8. Coordinate Quality
- **`VERIFIED` (`TIER_A_PIT`, inside state bounding box):** `101` observations
- **`PENDING` (`TIER_B_NON_PIT` — dumps or unknown features):** `23` observations
- **`NOT_AVAILABLE` (no PDF coordinates):** `96` observations
- **`EXCLUDED` (out of geographic range):** `0` observations
- **Overall Audit Status (`outputs/labels_audited.csv`):** `VERIFIED` (`33`), `PENDING` (`131`), `NOT_AVAILABLE` (`29`), `EXCLUDED` (`27`).

---

## 9. Unique Mine & Reporting-Year Coverage
- `0` duplicate `mine_id`s in `data/processed/mine_registry.csv`.
- `outputs/mine_identity_review.csv` flagged `32` review items:
  - `NAME_ONLY_NO_IBM_CODE`: `16` mines
  - `SIMILAR_NAME_STEM_MULTIPLE_IDS`: `10` groups (retained separately unless confirmed identical)
  - `NEARBY_MINE_LT_500M`: `6` entries (grouped via `cv_group_id` so Leave-One-Mine-Out CV does not leak adjacent pit windows).

---

## 10. Modelling-Eligible Mines
- **Label-eligible (`reject_share_sorted` verified):** **`51` unique mines** (`75` obs).
- **Ready now with PDF `TIER_A_PIT` coordinates (`modelling_eligible == True`):** **`27` unique mines** (`40` obs).
- **Gap to 40-lease synopsis target:** **`13` mines** — `24` of the `51` label-eligible mines already have valid `reject_share_sorted` labels and only lack `TIER_A_PIT` coordinates (`NO_COORD` or `TIER_B_NON_PIT`).

---

## 11. Identified Limitations
1. **Regional sorting bias:** Nonzero `reject_share_sorted` is heavily concentrated in Odisha (`73 / 75`), preventing a cross-belt Karnataka test on `reject_share` alone.
2. **Coordinate coverage:** `43.6%` of observations lack PDF coordinates, and PDF UTM points represent pit/dump reference points rather than full active-pit polygons.
3. **Derived Fe labels:** `fe_weighted_label` relies on declared grade brackets (`36` mines), and `28` of `44` rows have `class_sum_flag` outside `10%–115%` of ROM.
4. **OCR backlog:** `26` PDFs in `data/pdfs/` are scanned and remain excluded until OCRed.

---

## 12. Recommendations for Next Stage (Sentinel-2 F1–F4 Extraction)
1. **Geolocate the 24 already-labelled mines missing `TIER_A_PIT`** in QGIS / PARIVESH (bringing `modelling_eligible` from `27` to **`40–51` mines** without needing new PDFs).
2. **Digitize active-pit polygons** around all `TIER_A_PIT` points (and verify `TIER_B_NON_PIT` points on high-res imagery) so Sentinel-2 pixels come strictly from bare pit benches (`NDVI <= 0.25`, `NDWI <= 0`, `SCL` cloud-masked).
3. **Match imagery to `s2_dry_season_window` (`data_fy` Nov–Mar)** rather than `reporting_year`.
4. **Use `cv_group_id` for Leave-One-Mine-Out CV** to prevent spatial leakage across multi-year observations and `< 500 m` neighboring leases.
5. **Run `fe_weighted_label` as a secondary cross-state check** (covering Odisha, Karnataka, and Jharkhand) alongside primary `reject_share` ranking.
