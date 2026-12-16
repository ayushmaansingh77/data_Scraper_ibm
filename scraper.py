import re
from datetime import datetime
from urllib.parse import urljoin, quote

import pandas as pd
import requests
from bs4 import BeautifulSoup

import config

# Header text -> our field name. Regexes tolerate wording differences between regions.
HEADER_PATTERNS = {
    "state": r"^state",
    "district": r"^district",
    "mineral": r"^mineral",
    "insp_date": r"^date of inspection",
    "insp_type": r"^type of inspection",
    "officer": r"^name of inspecting",
    "mine_name": r"^name of (the )?mine",
    "owner": r"^owner",
    "violation_date": r"^date of (issue of )?violation",
}


def norm(text):
    return re.sub(r"\s+", " ", text).strip().lower()


def find_cols(header_cells):
    cols = {}
    for i, cell in enumerate(header_cells):
        h = norm(cell.get_text(" "))
        for key, pattern in HEADER_PATTERNS.items():
            if key not in cols and re.search(pattern, h):
                cols[key] = i
                break
    return cols


def clean_url(base, href):
    full = urljoin(base, href.strip())
    return quote(full, safe=":/?&=%#")  # encodes spaces; leaves existing %XX alone


def parse_date(s):
    """Handles 21/06/2024 and 16.07.2024 (assumes day-first). Returns ISO date or ''."""
    m = re.search(r"(\d{1,2})[./\-](\d{1,2})[./\-](\d{2,4})", s)
    if not m:
        return ""
    d, mo, y = map(int, m.groups())
    if y < 100:
        y += 2000
    try:
        return datetime(y, mo, d).date().isoformat()
    except ValueError:
        return ""


def scrape_page(url, tag):
    r = requests.get(url, headers=config.HEADERS, timeout=30)
    r.raise_for_status()
    soup = BeautifulSoup(r.text, "html.parser")

    # Some regional pages have no "type of inspection" column; the page title says MCDR.
    heads = " ".join(h.get_text(" ", strip=True)
                     for h in soup.find_all(["h1", "h2", "h3"])).lower()
    page_is_mcdr = "mcdr inspection" in heads

    rows_out = []
    for table in soup.find_all("table"):
        cols = None
        for tr in table.find_all("tr"):
            cells = tr.find_all(["td", "th"])
            if not cells:
                continue

            if cols is None:  # still looking for the header row
                found = find_cols(cells)
                if "insp_date" in found and "mine_name" in found:
                    cols = found
                continue

            if len(cells) <= max(cols.values()):
                continue

            def get(key):
                return cells[cols[key]].get_text(" ", strip=True) if key in cols else ""

            # PDF link normally sits in the inspection-date cell; fall back to any .pdf link
            link = cells[cols["insp_date"]].find("a", href=True)
            if link is None:
                link = next((a for c in cells for a in c.find_all("a", href=True)
                             if a["href"].lower().split("?")[0].endswith(".pdf")), None)

            if "insp_type" in cols:
                insp_type = get("insp_type")
            else:
                insp_type = "MCDR" if page_is_mcdr else "NOT STATED"

            name = get("mine_name")
            ml = re.search(r"\bML\.?\s*(?:No\.?)?\s*(\d{3,5})", name, re.I)

            rows_out.append({
                "tracker_tag": tag,
                "tracker_url": url,
                "state": get("state"),
                "district": get("district"),
                "mineral_raw": get("mineral"),
                "inspection_date_raw": get("insp_date"),
                "inspection_date": parse_date(get("insp_date")),
                "inspection_type": insp_type,
                "officer": get("officer"),
                "mine_name_raw": name,
                "ml_number": ml.group(1) if ml else "",
                "owner": get("owner"),
                "violation_date_raw": get("violation_date"),
                "pdf_url": clean_url(url, link["href"]) if link else "",
            })
    return rows_out


def classify(df):
    df["state_norm"] = df["state"].str.upper().str.strip()
    m = df["mineral_raw"].str.lower()
    n = df["mine_name_raw"].str.lower()
    t = df["inspection_type"].str.upper()

    df["is_iron"] = m.str.contains("iron")
    # Iron-Mn leases tagged only as Manganese: keep and flag, never silently drop
    df["maybe_iron_mn"] = (
        (m.str.contains("mangan") & n.str.contains("iron"))
        | (m.str.contains("iron") & m.str.contains("mangan"))
    )
    df["needs_review"] = df["maybe_iron_mn"] & ~df["is_iron"]
    # Exclude only rows whose page states a non-MCDR type (RMP, virtual inspection, ...).
    # If the page states no type, keep the row and mark it as unverified.
    df["is_mcdr"] = t.str.contains("MCDR") | t.eq("NOT STATED")
    df["type_verified"] = t.str.contains("MCDR")
    df["multi_mine_row"] = n.str.contains(r"1\)") & n.str.contains(r"2\)")
    df["is_draft"] = df["pdf_url"].str.lower().str.contains("draft")
    df["study_belt"] = (
        df["state_norm"].map(config.STATE_TO_BELT).fillna("outside study belts")
    )

    def reason(r):
        if not (r.is_iron or r.maybe_iron_mn):
            return "not iron"
        if not r.is_mcdr:
            return f"inspection type '{r.inspection_type}'"
        if r.multi_mine_row:
            return "several mines in one row"
        if not r.pdf_url:
            return "no PDF link"
        if config.TARGET_STATES and r.state_norm not in config.TARGET_STATES:
            return f"state not targeted ({r.state})"
        return ""

    df["exclusion_reason"] = df.apply(reason, axis=1)
    df["download"] = df["exclusion_reason"].eq("")
    return df


def main():
    all_rows = []
    for p in config.INDEX_PAGES:
        rows = scrape_page(p["url"], p["tag"])
        print(f'{p["tag"]}: {len(rows)} rows scraped')
        all_rows += rows

    if not all_rows:
        print("0 rows found. Column headers may differ; inspect the page.")
        return

    df = pd.DataFrame(all_rows)
    df = df.drop_duplicates(
        subset=["pdf_url", "mine_name_raw", "inspection_date_raw"]
    )
    df = classify(df)

    config.DATA.mkdir(exist_ok=True)
    df.to_csv(config.REGISTRY, index=False)               # every row, with reasons
    df[df["download"]].to_csv(config.IRON_REGISTRY, index=False)

    print("\nRows per state (all minerals):")
    print(df["state_norm"].value_counts().to_string())
    print("\nWhy rows were excluded:")
    print(df["exclusion_reason"].replace("", "OK (download)").value_counts().to_string())
    print("\nIron ore rows to download:")
    print(df[df["download"]][["state", "inspection_date_raw", "mine_name_raw",
                              "needs_review", "is_draft", "type_verified"]].to_string(index=False))
    print(f"\nSaved: {config.REGISTRY}\nSaved: {config.IRON_REGISTRY}")


if __name__ == "__main__":
    main()