import sys, time
import pandas as pd
import requests
import config as C
from scraper import scrape_page
from downloader import make_filename

URL = sys.argv[1] if len(sys.argv) > 1 else "https://ibm.gov.in/IBMPortal/pages/mcdr-inspection-reports--amp--violation-letters---2022-23----bengalore-region----page--4"
TAG = sys.argv[2] if len(sys.argv) > 2 else "2022-23_bengalore_p4"

rows = scrape_page(URL, TAG)
df = pd.DataFrame(rows)
print(f"Scraped {len(df)} total rows from {TAG}")

if len(df) == 0:
    raise SystemExit("No rows scraped from URL.")

# Filter to iron ore rows with a PDF URL
is_iron = df["mineral_raw"].str.contains(r"\biron\b|\bfe\b|hematite|magnetite", case=False, na=False)
has_pdf = df["pdf_url"].astype(str).str.strip() != ""
iron = df[is_iron & has_pdf].copy().reset_index(drop=True)
print(f"Iron-ore rows with PDF URL: {len(iron)}")
print("Minerals found:", df["mineral_raw"].value_counts().to_dict())

C.PDF_DIR.mkdir(parents=True, exist_ok=True)
iron["local_pdf"] = ""
iron["download_status"] = ""

for i, row in iron.iterrows():
    path = C.PDF_DIR / make_filename(row)
    if path.exists():
        iron.at[i, "local_pdf"] = path.name
        iron.at[i, "download_status"] = "cached"
        continue
    try:
        r = requests.get(row["pdf_url"], headers=C.HEADERS, timeout=60)
        r.raise_for_status()
        if not r.content.startswith(b"%PDF"):
            raise ValueError("response is not a PDF")
        path.write_bytes(r.content)
        iron.at[i, "local_pdf"] = path.name
        iron.at[i, "download_status"] = "ok"
        print(f"  ok: {path.name}")
    except Exception as e:
        iron.at[i, "download_status"] = f"FAILED: {e}"
        print(f"  FAILED: {row['mine_name_raw']}: {e}")
    time.sleep(C.DELAY_SEC)

out_csv = C.PROCESSED / f"scraped_{TAG}.csv"
iron.to_csv(out_csv, index=False)
print("Saved:", out_csv)
print(iron["download_status"].value_counts().to_string())
