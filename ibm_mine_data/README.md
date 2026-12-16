# IBM Iron Ore MCDR Dataset & Audit Pipeline (Module C)

Extracted, audited, and geo-referenced mining-lease dataset derived from **Indian Bureau of Mines (IBM) MCDR Inspection Reports**, prepared for **Module C (Sentinel-2 ore-quality ranking)**.

---

## External Data Downloads (Google Drive)

The raw PDFs and extracted page-text JSONs are hosted on Google Drive (excluded from Git due to size):

- **Source PDFs (`ibm_mine_data/pdfs/`, 261 files):** [Download from Google Drive](<PASTE_PDFS_DRIVE_LINK_HERE>)
- **Extracted Raw Text & Sections (`ibm_mine_data/raw/`):** [Download from Google Drive](<PASTE_RAW_DRIVE_LINK_HERE>)

Place the downloaded folders at `ibm_mine_data/pdfs/` and `ibm_mine_data/raw/` if you want to re-run PDF extraction from scratch.

---

## Quick Start: Which File Should I Use?

| Goal | File | Rows × Cols |
|---|---|---|
| **Module C Modelling (Primary)** | [`ibm_mine_data/outputs/module_c_labels_with_classes.csv`](ibm_mine_data/outputs/module_c_labels_with_classes.csv) | 220 × 22 |
| **QGIS Spatial Pilot** | [`ibm_mine_data/outputs/module_c_qgis_input.csv`](ibm_mine_data/outputs/module_c_qgis_input.csv) | 101 × 8 |
| **Full Audited Dataset** | [`ibm_mine_data/outputs/labels_audited.csv`](ibm_mine_data/outputs/labels_audited.csv) | 220 × 104 |
| **Research Audit Report** | [`ibm_mine_data/outputs/eda/audit_summary.md`](ibm_mine_data/outputs/eda/audit_summary.md) | — |
| **Canonical Source Table** | [`ibm_mine_data/final/labels_v1.csv`](ibm_mine_data/final/labels_v1.csv) | 220 × 91 |

- Filter `ibm_mine_data/outputs/module_c_labels_with_classes.csv` to **`modelling_eligible == True`** (`40` mine-year observations across **`27` unique mines**) for records with both verified `reject_share` and `TIER_A_PIT` coordinates.
- Filter to **`label_modelling_eligible == True`** (`75` observations across **`51` unique mines**) for all verified `reject_share` labels (including `24` mines awaiting pit polygon digitization).

---

## Folder Reference (`ibm_mine_data/`)

### 1. `ibm_mine_data/outputs/` (Audited Tables, QGIS Inputs & EDA)
- **`ibm_mine_data/outputs/module_c_labels_with_classes.csv`** (`220 × 22`): Clean mine-year modelling table with `reject_share_calculated`, `ore_quality_class` (`High` / `Medium` / `Low` terciles: `q33 = 0.0627`, `q67 = 0.2105`), `data_fy`, `latitude`, `longitude`, `spatial_tier`, `cv_group_id`, and eligibility flags.
- **`ibm_mine_data/outputs/module_c_labels.csv`** (`220 × 21`): Same modelling table prior to tercile class assignment.
- **`ibm_mine_data/outputs/module_c_qgis_input.csv`** (`101 × 8`): Decimal-degree WGS84 pit coordinates (`longitude` = X, `latitude` = Y) for `coordinate_validation_status == "VERIFIED"` rows (`66` unique mines).
- **`ibm_mine_data/outputs/labels_audited.csv`** (`220 × 104`): Preserves all 91 columns from `ibm_mine_data/final/labels_v1.csv` plus programmatic validation statuses (`reject_share_validation`, `quantity_validation_status`, `fe_validation_status`, `coordinate_validation_status`, `overall_audit_status`, `audit_notes`, `label_modelling_eligible`, `satellite_modelling_eligible`, `modelling_eligible`).
- **`ibm_mine_data/outputs/coordinate_verification.csv`** (`124 × 18`): Multi-year coordinate spread (`max 2.476 km`), state belt bounding-box checks (`0` failures), and `< 500 m` close-pair flags.
- **`ibm_mine_data/outputs/mine_identity_review.csv`** (`32 × 4`): Ambiguous mine identities (`16` name-only mines without IBM codes, `10` similar-stem groups, `6` `< 500 m` neighbors) flagged for manual review.
- **`ibm_mine_data/outputs/audit_metrics.json`**: Machine-readable summary of all audit counts.
- **`ibm_mine_data/outputs/eda/`**:
  - `audit_summary.md` — Full 12-section research audit report.
  - `missingness_summary.csv` (`19 × 5`) — Observation-level and mine-level missingness.
  - `quality_classes_summary.json` — Tercile thresholds, class counts, and state breakdown.
  - `01_reject_share_distribution.png` through `07_tercile_class_distribution.png` — EDA figures.

### 2. `ibm_mine_data/final/`
- `labels_v1.csv` (`220 × 91`) — Canonical cleaned IBM dataset (read-only input to the audit pipeline).

### 3. `ibm_mine_data/processed/`
- `report_ids.csv` (`260 × 3`), `pdf_triage_v2.csv` (`260 × 7`), `report_registry.csv` (`260 × 21`) — Report indexing, scan triage, and document-type classification (`233` inspection reports, `26` scanned, `1` violation notice).
- `mine_registry.csv` (`138 × 13`), `mine_id_crosswalk.csv` (`105 × 5`) — Unique mine registry and `old_mine_id → new_mine_id` crosswalk.
- `section3_items.csv` (`1,280 × 6`), `section7_class_quantities.csv` (`394 × 7`), `section9_and_geo.csv` (`233 × 11`) — Extracted Section 3 (`3b`–`3g`), grade-class quantity tables, Section `9e`, and geo/area fields.
- `reject_share_audit.csv` (`14 × 15`), `duplicate_mine_years.csv` (`26 × 72`) — Outlier and duplicate-year audit logs.
- `scraped_*.csv` — Scraped tracker metadata (`2022-23_bengalore_p4`, `2022-23_bhubaneswar_p1`, `2025-26_ranchi_p1`).
- `grade_observations.csv` (`2,361 × 21`), `extraction_review.csv` (`1,844 × 21`), `section3_grade_types.csv` (`421 × 9`) — Candidate Fe text extractions.

### 4. `ibm_mine_data/pdfs/` & `ibm_mine_data/raw/` (Hosted on Google Drive)(https://drive.google.com/drive/folders/1jfo1PJaGEy6XNbh0IL9a-oEldPmtMa3B?usp=drive_link)
- `ibm_mine_data/pdfs/` (`261` files) — Downloaded IBM MCDR PDFs.
- `ibm_mine_data/raw/extracted_text/` (`260` JSONs) & `ibm_mine_data/raw/extracted_sections/` (`174` JSONs) — Per-page PyMuPDF text and Section 3/7/9 snippets.
- `ibm_mine_data/iron_registry.csv`, `ibm_mine_data/mine_registry.csv`, `ibm_mine_data/pdf_triage.csv`: Original scraper/inventory outputs (kept untouched).

---

## Reproducing the Audit & Pipeline

```powershell
# Re-run automated audit, Module C table export, quality classes, and coordinate check
.\venv\Scripts\python.exe scripts/audit_ibm_dataset.py
.\venv\Scripts\python.exe scripts/create_quality_classes.py
.\venv\Scripts\python.exe scripts/verify_coordinates.py

# Or rebuild labels_v1.csv from ibm_mine_data/processed/ (or add a new IBM URL with --url and --tag)
.\venv\Scripts\python.exe run_pipeline.py --rebuild-only
```
