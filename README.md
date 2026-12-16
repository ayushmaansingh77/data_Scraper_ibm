# IBM Iron Ore MCDR Dataset & Audit Pipeline (Module C)

> **Research Project:** Satellite-based iron ore quality assessment at the mining-lease level using **Indian Bureau of Mines (IBM) MCDR Inspection Reports** and **Sentinel-2** imagery.  
> **Author:** `<AUTHOR_NAME>` — `<INSTITUTION>`  
> **License:** `<LICENSE_e.g._MIT_or_CC-BY-4.0>`

---

## Overview

This repository scrapes, parses, audits, and geo-references IBM MCDR inspection reports (`ibm_mine_data/pdfs/`) into a reproducible mining-lease label dataset for **Module C (Ore-Quality Ranking)**:

- **Primary target:** `reject_share = reject_quantity / ROM_quantity` (higher reject share indicates more low-grade material relative to run-of-mine production; split into `High` / `Medium` / `Low` quality terciles on nonzero sorting mines).
- **Secondary target:** `fe_weighted_label` (tonnage-weighted midpoint `% Fe` from declared grade-class production tables, kept strictly separate from `reject_share` and point reject/sub-grade grades).
- **Temporal alignment:** `data_fy` extracts the actual financial year covered by the report's production figures (in `209 / 220` reports, `1` year earlier than the IBM listing year `reporting_year`) and maps it to `s2_dry_season_window` (Nov–Mar).

---

## External Data (Google Drive)

Raw PDFs and extracted per-page JSONs are excluded via [`.gitignore`](.gitignore) (only the empty `ibm_mine_data/pdfs/` and `ibm_mine_data/raw/` folders are tracked). Download them from Google Drive if you need to re-run PDF extraction from scratch:

- **Source PDFs (`ibm_mine_data/pdfs/`, 261 files):** `<PASTE_PDFS_DRIVE_LINK_HERE>`
- **Extracted Raw Text & Sections (`ibm_mine_data/raw/`):** `<PASTE_RAW_DRIVE_LINK_HERE>`

See [`ibm_mine_data/README.md`](ibm_mine_data/README.md) for the full inventory of `ibm_mine_data/` and `ibm_mine_data/outputs/`.

---

## Dataset Summary (Verified from `ibm_mine_data/outputs/audit_metrics.json`)

| Metric | Count |
|---|---:|
| Downloaded PDFs (`ibm_mine_data/pdfs/`) | 261 (`260` indexed: `233` inspection, `26` scanned, `1` violation notice) |
| Audited mine-year observations (`ibm_mine_data/outputs/labels_audited.csv`) | 220 |
| Unique mines (`mine_id`) | 131 (`128` `cv_group_id` clusters) |
| Label-eligible observations (`label_modelling_eligible == True`) | 75 (`51` unique mines) |
| Primary Module C eligible (`modelling_eligible == True`, label + `TIER_A_PIT`) | 40 (`27` unique mines) |
| Weighted Fe observations (`fe_weighted_label`, 100% reproduced) | 44 (`36` unique mines) |
| Tercile thresholds (`q33`, `q67` on `n=75` verified `reject_share`) | `0.0627`, `0.2105` (`High: 25`, `Medium: 25`, `Low: 25`) |

---

## Repository Structure

```text
├── README.md                        # Project overview (this file)
├── PROJECT_CONTEXT.md               # Detailed script-by-script architecture notes
├── run_pipeline.py                  # Single-command orchestrator for scraping + extraction + build
├── config.py                        # Central paths and scraper settings
├── scripts/
│   ├── audit_ibm_dataset.py         # Automated 7-part dataset audit & Module C export
│   ├── create_quality_classes.py    # Tercile ore-quality class builder + Plot 7
│   └── verify_coordinates.py        # Multi-year spread, belt bbox, and <500m pair check
├── ibm_mine_data/
│   ├── README.md                    # Detailed inventory of all ibm_mine_data/ and ibm_mine_data/outputs/ files
│   ├── outputs/                     # Audited tables, QGIS input, EDA plots & audit_summary.md
│   ├── final/                       # Canonical labels_v1.csv & build snapshots
│   ├── processed/                   # Registries, crosswalks, section tables & audit logs
│   ├── pdfs/                        # .gitkeep only (PDFs hosted on Google Drive)
│   └── raw/                         # .gitkeep only (JSONs hosted on Google Drive)
├── archive/                         # Superseded one-off migration/triage scripts
└── step01–step10 / *.py             # Modular extraction, scraping, and modelling scripts
```

---

## Pipeline Structure

The end-to-end workflow is orchestrated by [`run_pipeline.py`](run_pipeline.py) (extraction & cleaning) followed by `scripts/` (auditing, quality-class construction, and coordinate verification):

```mermaid
flowchart TD
    A["IBM MCDR Web Pages<br/>(scrape_and_add_url.py / scraper.py)"] --> B["ibm_mine_data/pdfs/<br/>(261 PDFs)"]
    B --> C["step01_report_ids.py<br/>(Stable RPT_XXXX IDs)"]
    C --> D["step02_extract_text.py<br/>(PyMuPDF JSONs + scan triage)"]
    D --> E["update_registry_new_reports.py<br/>+ filter_doc_types.py<br/>+ step04_mine_registry.py"]
    E --> F1["step06b_section3_items.py<br/>(Regex + find_tables + MPAS)"]
    E --> F2["step06c_label_options.py<br/>(Grade-class tables)"]
    E --> F3["step06d_section9_and_geo.py<br/>(Section 9e, district, area)"]
    F1 & F2 & F3 --> G["build_final_dataset_v3.py<br/>(col2 actuals + dedup)"]
    G --> H["extract_all_pdf_coords.py<br/>(DMS > UTM 45N/43N, PIT > DUMP)"]
    H --> I["audit_reject_outliers.py<br/>+ finalize_dataset_v1.py<br/>+ extract_data_fy.py"]
    I --> J["ibm_mine_data/final/labels_v1.csv<br/>(220 obs, 131 mines)"]
    J --> K["scripts/audit_ibm_dataset.py<br/>(7-part audit + EDA + Module C export)"]
    K --> L["scripts/create_quality_classes.py<br/>+ scripts/verify_coordinates.py"]
    L --> M["ibm_mine_data/outputs/<br/>module_c_labels_with_classes.csv<br/>module_c_qgis_input.csv"]
```

| Stage | Script(s) | Output |
|---|---|---|
| **1. Scrape & Download** | `scrape_and_add_url.py` (or `scraper.py` + `downloader.py`) | `ibm_mine_data/pdfs/`, `scraped_*.csv` |
| **2. IDs & Text Extraction** | `step01_report_ids.py`, `step02_extract_text.py` *(+ `step02b_ocr.py` for scanned)* | `report_ids.csv`, `pdf_triage_v2.csv`, `raw/extracted_text/` |
| **3. Registry & Doc Filter** | `update_registry_new_reports.py`, `filter_doc_types.py`, `step04_mine_registry.py` | `report_registry.csv`, `mine_registry.csv` |
| **4. Section & Geo Extraction** | `step06b_section3_items.py`, `step06c_label_options.py`, `step06d_section9_and_geo.py` | `section3_items.csv`, `section7_class_quantities.csv`, `section9_and_geo.csv` |
| **5. Clean, Geocode & Freeze** | `build_final_dataset_v3.py`, `extract_all_pdf_coords.py`, `audit_reject_outliers.py`, `finalize_dataset_v1.py`, `extract_data_fy.py` | `ibm_mine_data/final/labels_v1.csv`, `mine_id_crosswalk.csv` |
| **6. Audit & Module C Export** | `scripts/audit_ibm_dataset.py`, `scripts/create_quality_classes.py`, `scripts/verify_coordinates.py` | `ibm_mine_data/outputs/module_c_labels_with_classes.csv`, `module_c_qgis_input.csv`, `labels_audited.csv`, `eda/` |
| **7. Sentinel-2 Join & CV** | `step09_build_model_dataset.py`, `step10_evaluate_model.py` | `hyperspectral_model_dataset.csv`, `GroupKFold` metrics |

---

## Key Outputs for Module C

- **Modelling dataset:** [`ibm_mine_data/outputs/module_c_labels_with_classes.csv`](ibm_mine_data/outputs/module_c_labels_with_classes.csv) (`220 × 22`)
- **QGIS spatial pilot input:** [`ibm_mine_data/outputs/module_c_qgis_input.csv`](ibm_mine_data/outputs/module_c_qgis_input.csv) (`101 × 8`, decimal-degree `TIER_A_PIT` coordinates)
- **Full audited master table:** [`ibm_mine_data/outputs/labels_audited.csv`](ibm_mine_data/outputs/labels_audited.csv) (`220 × 104`)
- **Research audit report & figures:** [`ibm_mine_data/outputs/eda/audit_summary.md`](ibm_mine_data/outputs/eda/audit_summary.md) and `ibm_mine_data/outputs/eda/*.png`

---

## Setup & Reproduction

```powershell
# 1. Create/activate virtual environment and install core dependencies
python -m venv venv
.\venv\Scripts\python.exe -m pip install pandas numpy pymupdf tqdm pytesseract pillow pyproj matplotlib scikit-learn beautifulsoup4 requests

# 2. Re-run the automated audit, tercile classes, and coordinate verification
.\venv\Scripts\python.exe scripts/audit_ibm_dataset.py
.\venv\Scripts\python.exe scripts/create_quality_classes.py
.\venv\Scripts\python.exe scripts/verify_coordinates.py

# 3. Rebuild ibm_mine_data/final/labels_v1.csv from ibm_mine_data/processed/ (or add a new IBM URL)
.\venv\Scripts\python.exe run_pipeline.py --rebuild-only
# .\venv\Scripts\python.exe run_pipeline.py --url "<IBM_PAGE_URL>" --tag "<TAG>"
```

---

## Adding New IBM Web Page Links for Scraping

- **Incremental scrape into the existing dataset (recommended):** Pass any new IBM MCDR regional page URL directly to [`run_pipeline.py`](run_pipeline.py) (which invokes [`scrape_and_add_url.py`](scrape_and_add_url.py) and updates `ibm_mine_data/final/labels_v1.csv` without breaking existing `RPT_XXXX` or `mine_id`s):
  ```powershell
  .\venv\Scripts\python.exe run_pipeline.py --url "https://ibm.gov.in/IBMPortal/pages/<PAGE_SLUG>" --tag "<YEAR_REGION_PAGE>"
  ```
  Then re-run `scripts/audit_ibm_dataset.py` and `scripts/create_quality_classes.py` to refresh `ibm_mine_data/outputs/`.
- **Batch scraper list:** To add URLs for the standalone [`scraper.py`](scraper.py), append `{"url": "...", "tag": "..."}` entries to `INDEX_PAGES` in [`config.py`](config.py#L9-L14).
