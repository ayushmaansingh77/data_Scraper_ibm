"""
PDF triage: for every downloaded PDF, record text-layer quality, which key terms and
sections appear, on which pages, and which registry row the file belongs to.

Place this file in the project root next to config.py and run:  python inventory_pdfs.py
(If you keep it in a scripts/ subfolder, `import config` will fail.)

Everything here is a keyword heuristic for triage. It does NOT extract or verify any value.
"""
import re
import fitz  # PyMuPDF
import pandas as pd
import config

# ---------------------------------------------------------------
# 1. PATTERNS (matched case-insensitively on the lower-cased page text)
# ---------------------------------------------------------------
MARKERS = {
    "iron_ore": r"\biron\s+ore\b",
    "mineral_reject": r"\bmineral\s+rejects?\b",      # specific phrase
    "reject_any": r"\brejects?\b",                     # broad; weaker evidence
    "sub_grade": r"\bsub[\s-]?grade\b",
    "rule_45": r"\brule\s*[- ]?\s*45\b",
    "annual_return": r"\bannual\s+return\b",
    "exploitation": r"\bexploitation\b",               # Section 3 heading
    "mineral_conservation": r"\bmineral\s+conservation\b",  # Section 7 heading
    "lumps": r"\blumps?\b",
    "fines": r"\bfines?\b",
    "clo": r"\bclo\b|calibrated\s+lump",
    "concentrate": r"\bconcentrates?\b",
    "beneficiation": r"\bbeneficiation\b",
    "sorting": r"\bsorting\b",
    "rom": r"\brom\b|run[\s-]+of[\s-]+mine",
    # "62% Fe", "+45-55% Fe", "Fe 62%", "Fe(T) 62%"
    "fe_percentage": r"\d\s*%\s*fe\b|\bfe\b(?:\s*\(t\))?\W{0,6}\d+(?:\.\d+)?\s*%",
    "chemical_analysis": r"\bchemical\s+(?:analysis|composition)\b",
    "actual": r"\bactual\b",
    "proposed": r"\bproposed\b",
    "draft": r"\bdraft\b",
    "unit_tonnes": r"\btonnes?\b|\bmillion\s+t\b|\bmt\b|\bmil\.?\s*t\b",
    "unit_cubic": r"\bcu\.?\s*m\b|\bcubic\s+met(?:er|re)s?\b|\bm3\b|m³",
    # layout hints
    "part_i": r"\bpart\s*[- ]?\s*i\b",
    "mine_name_heading": r"mine\s+name",
}

# Record the page numbers for these (needed later for source_page traceability)
PAGE_MARKERS = ["mineral_reject", "sub_grade", "rule_45", "exploitation",
                "mineral_conservation", "fe_percentage", "lumps", "fines", "sorting"]

# IBM mine codes look like 30ORI13012 / 40ORI08061 (matched on original-case text)
MINE_CODE = re.compile(r"\b\d{2}[A-Z]{2,4}\d{4,6}\b")

COMPILED = {k: re.compile(v, re.IGNORECASE) for k, v in MARKERS.items()}


def triage_pdf(path):
    with fitz.open(path) as doc:
        page_texts = [p.get_text("text").strip() for p in doc]
    lengths = [len(t) for t in page_texts]
    total_pages = len(page_texts)
    pages_with_text = sum(n > 50 for n in lengths)
    ratio = pages_with_text / total_pages if total_pages else 0
    full_text = "\n".join(page_texts)

    row = {
        "filename": path.name,
        "size_kb": round(path.stat().st_size / 1024, 1),
        "pages": total_pages,
        "pages_with_text": pages_with_text,
        "text_page_ratio": round(ratio, 3),
        "total_chars": sum(lengths),
        "needs_ocr_review": ratio < 0.5 or sum(lengths) < 200,
        "extraction_status": "success",
    }

    for key, rx in COMPILED.items():
        row[key] = bool(rx.search(full_text))

    for key in PAGE_MARKERS:
        pages = [i + 1 for i, t in enumerate(page_texts) if COMPILED[key].search(t)]
        row[f"pages_{key}"] = ",".join(map(str, pages[:12]))

    codes = sorted(set(MINE_CODE.findall(full_text)))
    row["mine_codes_found"] = ";".join(codes[:5])

    row["iron_ore_candidate"] = row["iron_ore"] or (
        row["fe_percentage"] and (row["mineral_reject"] or row["sub_grade"]
                                  or row["lumps"] or row["fines"]))
    row["has_key_sections"] = (row["exploitation"] and row["mineral_conservation"]) \
        or row["rule_45"]
    return row


def main():
    pdf_files = sorted(config.PDF_DIR.rglob("*.pdf"))
    print(f"Found {len(pdf_files)} PDF files")

    rows = []
    for i, path in enumerate(pdf_files, start=1):
        print(f"[{i}/{len(pdf_files)}] {path.name}")
        try:
            rows.append(triage_pdf(path))
        except Exception as e:
            rows.append({"filename": path.name, "extraction_status": "error", "error": str(e)})

    df = pd.DataFrame(rows)

    # Join to the registry so every PDF stays linked to its mine, state and inspection date
    if config.IRON_REGISTRY.exists():
        reg = pd.read_csv(config.IRON_REGISTRY).fillna("")
        keep = [c for c in ["local_pdf", "tracker_tag", "state", "district", "mine_name_raw",
                            "owner", "inspection_date", "needs_review", "is_draft",
                            "type_verified", "pdf_url"] if c in reg.columns]
        df = df.merge(reg[keep], how="left", left_on="filename", right_on="local_pdf")
        df["in_registry"] = df["local_pdf"].notna()
        df = df.drop(columns=["local_pdf"])
    else:
        print("Registry file not found; skipping registry join.")

    config.DATA.mkdir(parents=True, exist_ok=True)
    out = config.DATA / "pdf_triage.csv"
    df.to_csv(out, index=False)

    print("\n" + "=" * 55 + "\nPDF TRIAGE SUMMARY\n" + "=" * 55)
    print(f"Total PDFs: {len(df)}")
    for col in ["needs_ocr_review", "iron_ore_candidate", "has_key_sections",
                "mineral_reject", "fe_percentage", "rule_45", "draft", "unit_cubic"]:
        if col in df.columns:
            print(f"{col}: {int(df[col].fillna(False).sum())}")
    if "in_registry" in df.columns:
        print(f"PDFs not found in registry: {int((~df['in_registry']).sum())}")

    show = [c for c in ["filename", "mine_name_raw", "pages", "pages_with_text",
                        "needs_ocr_review", "has_key_sections", "mineral_reject",
                        "fe_percentage", "mine_codes_found"] if c in df.columns]
    print("\nResults:")
    print(df[show].to_string(index=False, max_colwidth=38))
    print(f"\nSaved: {out}")


if __name__ == "__main__":
    main()