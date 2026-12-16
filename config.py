from pathlib import Path

ROOT = Path(__file__).parent
DATA = ROOT / "ibm_mine_data"
PDF_DIR = DATA / "pdfs"
REGISTRY = DATA / "mine_registry.csv"        # everything scraped, with reasons
IRON_REGISTRY = DATA / "iron_registry.csv"   # iron ore MCDR rows only

INDEX_PAGES = [
    {
        "url": "https://ibm.gov.in/IBMPortal/pages/mcdr-inspection-reports-and-violation-letters-2025-26--raipur-region-page-1?utm_source=chatgpt.com",
        "tag": "2025-26_raipur_p1",
    },
]

# Only download PDFs from these states. Set to None to download all states.
TARGET_STATES = {"ODISHA", "ORISSA", "JHARKHAND", "CHHATTISGARH", "KARNATAKA"}

# Tentative belt mapping by state. Check against the belt table in your synopsis.
STATE_TO_BELT = {
    "ODISHA": "Singhbhum-Keonjhar-Bonai",
    "ORISSA": "Singhbhum-Keonjhar-Bonai",
    "JHARKHAND": "Singhbhum-Keonjhar-Bonai",
    "CHHATTISGARH": "Bailadila",
    "KARNATAKA": "Bellary-Hospet-Sandur",
}

HEADERS = {"User-Agent": "Mozilla/5.0 (academic research project)"}
DELAY_SEC = 1.5

_BASE = Path(__file__).resolve().parent
TEXT_DIR     = _BASE / "ibm_mine_data" / "raw" / "extracted_text"
SECTION_DIR  = _BASE / "ibm_mine_data" / "raw" / "extracted_sections"
PROCESSED    = _BASE / "ibm_mine_data" / "processed"
FINAL        = _BASE / "ibm_mine_data" / "final"

IDS_CSV              = PROCESSED / "report_ids.csv"
TRIAGE2_CSV          = PROCESSED / "pdf_triage_v2.csv"
REPORT_REGISTRY_CSV  = PROCESSED / "report_registry.csv"
MINE_REGISTRY2_CSV   = PROCESSED / "mine_registry.csv"
GRADE_OBS_CSV        = PROCESSED / "grade_observations.csv"
REVIEW_CSV           = PROCESSED / "extraction_review.csv"
VERIFIED_CSV         = FINAL / "verified_grade_dataset.csv"
SPECTRAL_CSV         = FINAL / "mine_spectral_features.csv"
MODEL_CSV            = FINAL / "hyperspectral_model_dataset.csv"

for _d in (TEXT_DIR, SECTION_DIR, PROCESSED, FINAL):
    _d.mkdir(parents=True, exist_ok=True)

