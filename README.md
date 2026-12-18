# GTM Buying-Signal Engine (Python + Serper API)

A lightweight, code-first buying-signal pipeline built to replace static lead lists and expensive no-code scraping seats. It monitors live hiring and funding triggers across North America, Europe, and ANZ, filters out recruiting/agency noise, extracts clean company entities, and outputs a deduplicated CSV ready for enrichment.

## The Problem It Solves
- **Static lists decay fast:** Pulling generic databases leads to low reply rates and saturated prospects.
- **No-code markups:** Running multi-region signal checks inside drag-and-drop tools burns credits quickly.
- **Noise pollution:** Raw job and funding searches are full of staffing agencies, listicles, and category pages.

## Architecture & Signals Tracked
1. **Direct ATS Hiring Signals (Fresh):** Queries Ashby, Greenhouse, Lever, and individual SEEK job postings (`/job/`) for active `SDR`, `BDR`, and `Founding AE` roles in vertical B2B SaaS (supply chain, logistics, manufacturing, procurement, operations).
2. **Split-Window Funding Signals:**
   - **Fresh Funding (Past 30 Days):** Pre-Seed to Series A announcements via `intitle:` headline matching.
   - **Post-Funding Sweet Spot (3–6 Months Ago):** Dynamically calculates rolling 90-to-180 day date windows (`after:`/`before:`) to catch startups entering board-pressure pipeline mode after initial agency spam dies down.
3. **Noise Filtering & Entity Extraction:**
   - Strips staffing/recruiting agencies, listicles, and non-ICP geographies using a keyword blacklist.
   - Parses company slugs directly from ATS URLs (`urllib.parse`) and extracts company names from funding headlines and SEEK titles via Regex.
   - Automatically drops unparseable roundup rows and deduplicates by company name.

## Tech Stack
- **Language:** Python 3
- **Search / Signal API:** [Serper.dev](https://serper.dev)
- **Libraries:** `requests`, `python-dotenv`, `re`, `csv`, `urllib.parse`
Install dependencies-
pip install -r requirements.txt

Create a .env file in the root folder and add your Serper API key:
SERPER_API_KEY=your_serper_api_key_here

Run the pipeline:
python find_leads.py

Output is saved locally to fresh_leads.csv with columns: signal_type, company_name, title, url, snippet.

## How to Run Locally
1. Clone the repository:
   ```bash
   git clone [https://github.com/samridhmakhija/gtm-buying-signal-engine.git](https://github.com/samridhmakhija/gtm-buying-signal-engine.git)
   cd gtm-buying-signal-engine
