import hashlib
import re
import time
import pandas as pd
import requests
import config


def make_filename(row):
    slug = re.sub(r"[^a-z0-9]+", "_", str(row["mine_name_raw"]).lower())[:40]
    h = hashlib.md5(str(row["pdf_url"]).encode()).hexdigest()[:6]
    return f'{row["tracker_tag"]}_{slug}_{h}.pdf'


def main():
    df = pd.read_csv(config.IRON_REGISTRY).fillna("")
    config.PDF_DIR.mkdir(parents=True, exist_ok=True)

    df["local_pdf"] = ""
    df["download_status"] = ""

    for i, row in df.iterrows():
        path = config.PDF_DIR / make_filename(row)

        if path.exists():
            df.at[i, "local_pdf"] = path.name
            df.at[i, "download_status"] = "cached"
            continue

        try:
            r = requests.get(row["pdf_url"], headers=config.HEADERS, timeout=60)
            r.raise_for_status()
            if not r.content.startswith(b"%PDF"):
                raise ValueError("response is not a PDF")
            path.write_bytes(r.content)
            df.at[i, "local_pdf"] = path.name
            df.at[i, "download_status"] = "ok"
            print(f"ok      {path.name}")
        except Exception as e:
            df.at[i, "download_status"] = f"FAILED: {e}"
            print(f"FAILED  {row['mine_name_raw']}: {e}")

        time.sleep(config.DELAY_SEC)

    df.to_csv(config.IRON_REGISTRY, index=False)
    print("\n", df["download_status"].value_counts().to_string())


if __name__ == "__main__":
    main()