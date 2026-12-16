# IBM Iron Ore MCDR Pipeline — Project Context

This file documents the streamlined project layout, active scripts, and final datasets.

## 1. Directory Layout
- `data/pdfs/` — 260 downloaded IBM MCDR PDFs.
- `data/iron_registry.csv`, `data/mine_registry.csv`, `data/pdf_triage.csv` — Original scraper/inventory outputs (untouched).
- `data/raw/extracted_text/` — Per-report extracted page text JSONs (`RPT_0001.json`–`RPT_0260.json`).
- `data/raw/extracted_sections/` — Legacy Section 3/7/9 keyword hit snippets.
- `data/processed/` — Intermediate registries (`report_registry.csv`, `mine_registry.csv`, `mine_id_crosswalk.csv`, `section3_items.csv`, `section7_class_quantities.csv`, `section9_and_geo.csv`, `reject_share_audit.csv`, `scraped_*.csv`).
- `data/final/` — Final datasets:
  - **`labels_v1.csv`** (canonical clean dataset; synced with `mine_fe_dataset_v3.csv` and `mine_fe_dataset_v3_geo.csv`).
- `archive/` — Superseded one-off migration/triage scripts preserved for reference.

---

## 2. Single-Command Runner
- **`run_pipeline.py`**: Orchestrates the full active pipeline end-to-end:
  - `.\venv\Scripts\python.exe run_pipeline.py --url "<URL>" --tag "<TAG>"` — scrape, download, extract, and rebuild `labels_v1.csv`.
  - `.\venv\Scripts\python.exe run_pipeline.py` — run full extraction + build on current `data/pdfs/`.
  - `.\venv\Scripts\python.exe run_pipeline.py --rebuild-only` — skip PDF text/section extraction and rebuild `labels_v1.csv` from `data/processed/`.

---

## 3. Active Scripts in Project Root

### Scraping & IDs
- `config.py` — Central paths (`PDF_DIR`, `TEXT_DIR`, `PROCESSED`, `FINAL`, CSV constants) and scraper settings.
- `scraper.py` / `downloader.py` / `inventory_pdfs.py` / `diagnose_page.py` — Original scraper & diagnostic scripts (untouched).
- `scrape_and_add_url.py` — Scrapes a new IBM MCDR URL (`--url`, `--tag`), filters to iron ore, downloads new PDFs, and saves `data/processed/scraped_<TAG>.csv`.
- `step01_report_ids.py` — Assigns stable `RPT_XXXX` IDs to PDFs in `data/pdfs/` (`data/processed/report_ids.csv`).
- `step02_extract_text.py` — Extracts per-page text with PyMuPDF and flags scanned PDFs (`data/processed/pdf_triage_v2.csv`).
- `step02b_ocr.py` — Tesseract OCR fallback for `likely_scanned=True` PDFs (requires Tesseract installed).
- `update_registry_new_reports.py` — Incrementally adds new `RPT_XXXX` rows to `report_registry.csv` using `scraped_*.csv` without overwriting existing metadata.
- `filter_doc_types.py` — Classifies reports into `INSPECTION_REPORT`, `SCANNED`, or `VIOLATION_NOTICE` (`doc_type` column).
- `step04_mine_registry.py` — Deduplicates mines by `ibm_mine_code_confirmed` (or normalized name when no code) into `M0001+` IDs (`max(used_nums) + 1` to avoid collisions).

### Section & Feature Extraction
- `step06b_section3_items.py` — Extracts Section 3 items `3b`–`3g` using regex, `pymupdf` `find_tables()` fallback (`p2` layout), and 2025-26 MPAS/STR parser (`data/processed/section3_items.csv`).
- `step06c_label_options.py` — Audits `3e`/`3g` point vs. range grades and extracts grade-class quantity tables (`data/processed/section7_class_quantities.csv`).
- `step06d_section9_and_geo.py` — Extracts Section `9e` (`mr_qty_9e_t`), district, lease/pit area (`lease_area_ha`, `pit_area_ha`), and raw coordinates (`data/processed/section9_and_geo.csv`).

### Dataset Build, Coordinate & FY Cleaning
- `build_final_dataset_v3.py` — Filters to `INSPECTION_REPORT`, computes `reject_share_sorted` (`col2` actuals), `fe_weighted_label`, `class_sum_to_rom`, converts initial UTMs, and deduplicates by `(mine_id, reporting_year)`.
- `extract_all_pdf_coords.py` — Extracts all DMS and UTM (`45N` Odisha/Jharkhand, `43N` Karnataka) coordinates, enforces `PDF_DMS > PDF_UTM` and `PIT > DUMP`, assigns `spatial_tier` (`TIER_A_PIT` / `TIER_B_NON_PIT`), and flags `< 500 m` neighbors (`nearby_mine_flag`).
- `audit_reject_outliers.py` — Flags `LOW_LT_1PCT` / `HIGH_GT_85PCT` outliers and exports `data/processed/reject_share_audit.csv`.
- `finalize_dataset_v1.py` — Writes `data/processed/mine_id_crosswalk.csv`, assigns `cv_group_id` for `< 500 m` adjacent leases, adds DMS-vs-UTM comparison columns, applies PDF-verified outlier fixes, computes `sal_sub_rej_to_rom`, and freezes `labels_v1.csv`.
- `extract_data_fy.py` — Extracts the actual financial year covered by production figures (`data_fy`, `data_fy_source`, `fy_offset`, `s2_dry_season_window`).

### Modelling & Diagnostics
- `status_report.py` — Prints row counts, columns, and status across `data/` and `data/processed/`.
- `step09_build_model_dataset.py` — Joins verified grade labels with `data/final/mine_spectral_features.csv` on `mine_id`.
- `step10_evaluate_model.py` — Runs `GroupKFold` cross-validation by `mine_id` using `RandomForestRegressor`.
