# IBM Iron Ore MCDR Dataset & Audit Pipeline (Module C)

> **Research Project:** Satellite-based iron ore quality assessment at the mining-lease level using **Indian Bureau of Mines (IBM) MCDR Inspection Reports** and **Sentinel-2** imagery.  
> **Author:** `<AUTHOR_NAME>` — `<INSTITUTION>`  
> **License:** `<LICENSE_e.g._MIT_or_CC-BY-4.0>`

---

## Overview

This repository scrapes, parses, audits, and geo-references IBM MCDR inspection reports (`data/pdfs/`) into a reproducible mining-lease label dataset for **Module C (Ore-Quality Ranking)**:

- **Primary target:** `reject_share = reject_quantity / ROM_quantity` (higher reject share indicates more low-grade material relative to run-of-mine production; split into `High` / `Medium` / `Low` quality terciles on nonzero sorting mines).
- **Secondary target:** `fe_weighted_label` (tonnage-weighted midpoint `% Fe` from declared grade-class production tables, kept strictly separate from `reject_share` and point reject/sub-grade grades).
- **Temporal alignment:** `data_fy` extracts the actual financial year covered by the report's production figures (in `209 / 220` reports, `1` year earlier than the IBM listing year `reporting_year`) and maps it to `s2_dry_season_window` (Nov–Mar).

---

## External Data (Google Drive)

Raw PDFs and extracted per-page JSONs are excluded via [`.gitignore`](.gitignore) (only the empty `data/pdfs/` and `data/raw/` folders are tracked). Download them from Google Drive if you need to re-run PDF extraction from scratch:

- **Source PDFs (`data/pdfs/`, 261 files):** `<PASTE_PDFS_DRIVE_LINK_HERE>`
- **Extracted Raw Text & Sections (`data/raw/`):** `<PASTE_RAW_DRIVE_LINK_HERE>`

See [`data/README.md`](data/README.md) for the full inventory of `data/` and `data/outputs/`.

---

## Dataset Summary (Verified from `data/outputs/audit_metrics.json`)

| Metric | Count |
|---|---:|
| Downloaded PDFs (`data/pdfs/`) | 261 (`260` indexed: `233` inspection, `26` scanned, `1` violation notice) |
| Audited mine-year observations (`data/outputs/labels_audited.csv`) | 220 |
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
├── data/
│   ├── README.md                    # Detailed inventory of all data/ and data/outputs/ files
│   ├── outputs/                     # Audited tables, QGIS input, EDA plots & audit_summary.md
│   ├── final/                       # Canonical labels_v1.csv & build snapshots
│   ├── processed/                   # Registries, crosswalks, section tables & audit logs
│   ├── pdfs/                        # .gitkeep only (PDFs hosted on Google Drive)
│   └── raw/                         # .gitkeep only (JSONs hosted on Google Drive)
├── archive/                         # Superseded one-off migration/triage scripts
└── step01–step10 / *.py             # Modular extraction, scraping, and modelling scripts
```

---

## Key Outputs for Module C

- **Modelling dataset:** [`data/outputs/module_c_labels_with_classes.csv`](data/outputs/module_c_labels_with_classes.csv) (`220 × 22`)
- **QGIS spatial pilot input:** [`data/outputs/module_c_qgis_input.csv`](data/outputs/module_c_qgis_input.csv) (`101 × 8`, decimal-degree `TIER_A_PIT` coordinates)
- **Full audited master table:** [`data/outputs/labels_audited.csv`](data/outputs/labels_audited.csv) (`220 × 104`)
- **Research audit report & figures:** [`data/outputs/eda/audit_summary.md`](data/outputs/eda/audit_summary.md) and `data/outputs/eda/*.png`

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

# 3. Rebuild data/final/labels_v1.csv from data/processed/ (or add a new IBM URL)
.\venv\Scripts\python.exe run_pipeline.py --rebuild-only
# .\venv\Scripts\python.exe run_pipeline.py --url "<IBM_PAGE_URL>" --tag "<TAG>"
```
