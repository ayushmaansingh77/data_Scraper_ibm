import argparse
import subprocess
import sys

def run(cmd):
    print(f"\n>>> {' '.join(cmd)}")
    subprocess.run(cmd, check=True)

def main():
    ap = argparse.ArgumentParser(description="Run the IBM Iron Ore MCDR pipeline end-to-end.")
    ap.add_argument("--url", help="Optional IBM MCDR regional page URL to scrape and download first.")
    ap.add_argument("--tag", help="Tag for --url (e.g. 2024-25_raipur_p1). Required if --url is set.")
    ap.add_argument("--rebuild-only", action="store_true",
                    help="Skip PDF text/section extraction and only rebuild labels_v1.csv from extracted data.")
    args = ap.parse_args()

    py = sys.executable

    if args.url:
        if not args.tag:
            ap.error("--tag is required when --url is provided.")
        run([py, "scrape_and_add_url.py", args.url, args.tag])

    if not args.rebuild_only:
        for script in [
            "step01_report_ids.py",
            "step02_extract_text.py",
            "update_registry_new_reports.py",
            "filter_doc_types.py",
            "step04_mine_registry.py",
            "step06b_section3_items.py",
            "step06c_label_options.py",
            "step06d_section9_and_geo.py",
        ]:
            run([py, script])

    for script in [
        "build_final_dataset_v3.py",
        "extract_all_pdf_coords.py",
        "audit_reject_outliers.py",
        "finalize_dataset_v1.py",
        "extract_data_fy.py",
    ]:
        run([py, script])

    print("\nPipeline complete -> ibm_mine_data/final/labels_v1.csv")

if __name__ == "__main__":
    main()
