import os
import re
import csv
from pathlib import Path
from datetime import datetime, timedelta
from urllib.parse import urlparse
import requests
from dotenv import load_dotenv

# Always load .env from the exact same folder as this script
load_dotenv(Path(__file__).resolve().parent / ".env", override=True)
API_KEY = os.getenv("SERPER_API_KEY")
URL = "https://google.serper.dev/search"

if not API_KEY:
    raise SystemExit("ERROR: SERPER_API_KEY not found! Make sure '.env' is in the same folder as find_leads.py.")

# Dynamic 3-to-6 month window
today = datetime.today()
six_mo_ago = (today - timedelta(days=180)).strftime("%Y-%m-%d")
three_mo_ago = (today - timedelta(days=90)).strftime("%Y-%m-%d")

QUERIES = [
    # 1. ATS Job Boards (Cleanest source — company name is always in the URL)
    {
        "tag": "Jobs_Ashby_US_EU",
        "gl": "us",
        "tbs": "qdr:m",
        "q": 'site:jobs.ashbyhq.com ("SDR" OR "Founding AE" OR "Sales Development") ("supply chain" OR "logistics" OR "manufacturing" OR "procurement")'
    },
    {
        "tag": "Jobs_Greenhouse_US_EU",
        "gl": "gb",
        "tbs": "qdr:m",
        "q": 'site:boards.greenhouse.io ("SDR" OR "Founding AE" OR "Sales Development") ("supply chain" OR "logistics" OR "manufacturing" OR "procurement")'
    },
    {
        "tag": "Jobs_Lever_Global",
        "gl": "us",
        "tbs": "qdr:m",
        "q": 'site:jobs.lever.co ("SDR" OR "Founding AE" OR "Sales Development") ("supply chain" OR "logistics" OR "manufacturing" OR "operations")'
    },
    {
        "tag": "Jobs_Ashby_Ops_Global",
        "gl": "us",
        "tbs": "qdr:m",
        "q": 'site:jobs.ashbyhq.com ("SDR" OR "BDR" OR "Founding AE") ("warehouse" OR "freight" OR "fleet" OR "construction")'
    },
    # Only individual SEEK job ads (/job/), never category pages
    {
        "tag": "Jobs_AU_NZ_SEEK",
        "gl": "au",
        "tbs": "qdr:m",
        "q": '(site:seek.com.au/job OR site:seek.co.nz/job) ("SDR" OR "Sales Development") ("SaaS" OR "software") ("logistics" OR "manufacturing" OR "operations")'
    },

    # 2. Fresh Funding (Past 30 Days — requires funding verb in headline via intitle:)
    {
        "tag": "Funding_US_Canada_Fresh",
        "gl": "us",
        "tbs": "qdr:m",
        "q": 'intitle:("raises" OR "secures") ("pre-seed" OR "seed" OR "Series A") ("supply chain" OR "logistics" OR "manufacturing") "SaaS"'
    },
    {
        "tag": "Funding_Europe_Fresh",
        "gl": "gb",
        "tbs": "qdr:m",
        "q": 'intitle:("raises" OR "secures") ("pre-seed" OR "seed" OR "Series A") ("supply chain" OR "logistics" OR "procurement") ("UK" OR "Europe")'
    },
    {
        "tag": "Funding_AU_NZ_Fresh",
        "gl": "au",
        "tbs": "qdr:m",
        "q": 'intitle:("raises" OR "secures") ("pre-seed" OR "seed" OR "Series A") ("logistics" OR "supply chain" OR "construction" OR "manufacturing") ("Australia" OR "New Zealand")'
    },

    # 3. Sweet-Spot Funding (3 to 6 Months Ago)
    {
        "tag": "Funding_US_Canada_3to6Mo",
        "gl": "us",
        "tbs": None,
        "q": f'intitle:("raises" OR "secures") ("seed" OR "Series A") ("supply chain" OR "logistics" OR "manufacturing") "SaaS" after:{six_mo_ago} before:{three_mo_ago}'
    },
    {
        "tag": "Funding_Europe_3to6Mo",
        "gl": "gb",
        "tbs": None,
        "q": f'intitle:("raises" OR "secures") ("seed" OR "Series A") ("supply chain" OR "logistics" OR "procurement") ("UK" OR "Europe") after:{six_mo_ago} before:{three_mo_ago}'
    },
    {
        "tag": "Funding_AU_NZ_3to6Mo",
        "gl": "au",
        "tbs": None,
        "q": f'intitle:("raises" OR "secures") ("pre-seed" OR "seed" OR "Series A") ("logistics" OR "supply chain" OR "manufacturing") ("Australia" OR "New Zealand") after:{six_mo_ago} before:{three_mo_ago}'
    }
]

BLACKLIST = [
    "recruitment", "staffing", "talent partner", "on behalf of our client",
    "michael page", "hays", "robert walters", "randstad", "adecco",
    "bengaluru", "mumbai", "career-advice", "resume", "salary",
    "top 10", "top 20", "roundup", "startups to watch", "funding news",
    "how to", "guide to"
]

def extract_company(signal_type, title, url, snippet):
    # 1. Ashby / Greenhouse / Lever: company slug is the first path segment in the URL
    if any(host in url for host in ["ashbyhq.com", "greenhouse.io", "lever.co"]):
        path_parts = [p for p in urlparse(url).path.split("/") if p]
        if path_parts and path_parts[0].lower() not in ["embed", "jobs"]:
            return path_parts[0].replace("-", " ").replace("_", " ").title()

    # 2. Funding news: text right before "raises" / "secures" in the headline
    if "Funding" in signal_type:
        parts = re.split(r"\b(raises|secures|closes|lands|announces|bags|nabs)\b", title, flags=re.IGNORECASE)
        if len(parts) > 1:
            candidate = parts[0].strip(" -:|'\"•")
            # Drop generic prefixes like "Exclusive:" or "UK startup"
            candidate = re.sub(r"^(exclusive|breaking|news)\s*[:\-]\s*", "", candidate, flags=re.IGNORECASE)
            # Only accept if it looks like an actual company name (1 to 6 words)
            if 1 <= len(candidate.split()) <= 6:
                return candidate

    # 3. SEEK individual job pages: "Job Title - Company Name | SEEK" or "at Company" in snippet
    if "seek.com" in url or "seek.co.nz" in url:
        seek_match = re.search(r"-\s*([^|\-–]+?)\s*(?:\||-\s*SEEK)", title, flags=re.IGNORECASE)
        if seek_match:
            return seek_match.group(1).strip()
        snip_match = re.search(r"\bat\s+([A-Z][A-Za-z0-9&\.\s]{1,35}?)(?:\.|,|\s+This is|\s+Full)", snippet)
        if snip_match:
            return snip_match.group(1).strip()

    # 4. General "@ Company" or "at Company" in title
    at_match = re.search(r"(?:@|\bat\b)\s+([^|\-–]+)", title, flags=re.IGNORECASE)
    if at_match:
        return at_match.group(1).strip()

    return None

def search_serper(query, gl="us", tbs=None):
    headers = {"X-API-KEY": API_KEY, "Content-Type": "application/json"}
    payload = {"q": query, "gl": gl, "num": 10}
    if tbs:
        payload["tbs"] = tbs
    response = requests.post(URL, headers=headers, json=payload, timeout=15)
    response.raise_for_status()
    return response.json().get("organic", [])

def main():
    seen_companies = set()
    rows = []

    for item in QUERIES:
        try:
            results = search_serper(item["q"], gl=item["gl"], tbs=item["tbs"])
        except Exception as e:
            print(f"ERROR on [{item['tag']}]: {e}")
            continue

        kept = 0
        for r in results:
            link = r.get("link", "")
            title = r.get("title", "")
            snippet = r.get("snippet", "")
            combined = f"{title} {snippet} {link}".lower()

            if any(word in combined for word in BLACKLIST):
                continue

            company = extract_company(item["tag"], title, link, snippet)
            if not company:
                continue  # Automatically skip junk/roundup rows with no company name

            company_key = company.lower()
            if company_key in seen_companies:
                continue

            seen_companies.add(company_key)
            kept += 1
            rows.append({
                "signal_type": item["tag"],
                "company_name": company,
                "title": title,
                "url": link,
                "snippet": snippet
            })

        print(f"[{item['tag']}] -> kept {kept} clean companies (out of {len(results)} raw)")

    with open("fresh_leads.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["signal_type", "company_name", "title", "url", "snippet"])
        writer.writeheader()
        writer.writerows(rows)

    print(f"\nDone! Saved {len(rows)} clean, unique companies to fresh_leads.csv")

if __name__ == "__main__":
    main()