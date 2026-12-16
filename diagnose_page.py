import sys
import requests
from bs4 import BeautifulSoup
import config

url = sys.argv[1]
r = requests.get(url, headers=config.HEADERS, timeout=30)
print("Status:", r.status_code, "| final URL:", r.url, "| size:", len(r.text))

soup = BeautifulSoup(r.text, "html.parser")
with open("diagnose_raw.html", "w", encoding="utf-8") as f:
    f.write(r.text)

print("Headings:", [h.get_text(" ", strip=True) for h in soup.find_all(["h1", "h2", "h3"])][:5])

tables = soup.find_all("table")
print("Tables found:", len(tables))
for i, t in enumerate(tables):
    rows = t.find_all("tr")
    print(f"\n--- Table {i}: {len(rows)} rows ---")
    for tr in rows[:3]:
        cells = tr.find_all(["th", "td"])
        print([c.get_text(' ', strip=True)[:30] for c in cells])

pdf_links = [a["href"] for a in soup.find_all("a", href=True) if ".pdf" in a["href"].lower()]
print("\nPDF links on page:", len(pdf_links))
print(pdf_links[:3])