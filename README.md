# 🎯 Facebook Ads Niche & AI/Tech Opportunity Radar

> A portable, zero-cost, low-supervision autonomous radar designed to discover unsaturated e-commerce niche opportunities for **Facebook Ads** and high-leverage **AI/Tech advancements**. Runs locally on any PC (Windows, macOS, Linux) or automatically on **GitHub Actions**.

---

## ⚡ Key Highlights

- **Zero-Cost & Free-Tier First**: Leverages free public data feeds (Reddit JSON, Google Trends RSS, Meta Ad Library checks, Hacker News API, Product Hunt Atom, GitHub Trending) and free-tier AI APIs.
- **Dual AI Scoring with Fallback**: Primary scoring via **Google AI Studio (Gemini 2.5 Flash)** with automatic fallback to **OpenRouter (`openrouter/free`)** and an offline deterministic rule-based engine.
- **Target Google Sheet Synchronization**: Automatically appends scored opportunities to the configured Google Sheet (`fbads01` / `1yHkzeHVN8vHqWZ1ZjDV1ppgUaiLB3cbh7TjzNPU-fJs`).
- **Daily Alert Digests**: Automated HTML & Plain-Text daily email digests with color-coded opportunity scores, hook angles, and direct competitor links.
- **Dry-Run & Mock Test Mode**: Safe offline verification without spending API quota, sending emails, or writing to live sheets.

---

## 📊 Google Sheet Log Columns (11 Target Columns Across Two Tabs)

Opportunities are automatically routed into two separate tabs — **`FacebookAd`** (Facebook Ads track) and **`Tech`** (AI/Tech track) — so the `Track` column is omitted. Each tab uses a structured Google Sheets table with 11 columns:

| # | Column Name | Description & Scale |
|---|---|---|
| 1 | `Date Found` | Detection date (`YYYY-MM-DD`) |
| 2 | `Opportunity / Trend Title` | High-impact, concise opportunity name |
| 3 | `Target Vertical` | Niche category (e.g. *Sleep & Wellness DTC*, *AI Marketing SaaS*) |
| 4 | `Demand Score (1-10)` | Consumer search volume, buyer urgency, viral interest (1 to 10) |
| 5 | `Saturation Score (1-10)` | Existing competitor density and ad fatigue in Meta Ad Library (1 to 10) |
| 6 | `Net Opportunity Score` | High demand + low saturation: $\text{clamp}(1.0, 10.0, \text{round}(1.3 \times \text{Demand} - 0.7 \times \text{Saturation}, 1))$ |
| 7 | `Why It's Unsaturated (Market Gap)` | Explains why incumbents are vulnerable (outdated creative, wrong avatar, poor hooks) |
| 8 | `Actionable Angle / Execution` | Concrete 3-second video hook, ad script idea, offer structure, or MVP |
| 9 | `Source & Signal Link` | Direct link to Reddit thread, Google Trends graph, or Meta Ad Library |
| 10 | `Alert Sent` | `Yes` / `No` / `Pending` |
| 11 | `Status` | Workflow status: `New`, `Reviewed`, `Testing`, `Ignored` |

---

## 📁 Repository Structure

```
FBAds/
│
├── .github/
│   └── workflows/
│       ├── radar.yml               # Daily scheduled GitHub Actions run (06:00 UTC) + manual trigger
│       └── test.yml                # CI pipeline running dry-run schema tests
│
├── config/
│   ├── __init__.py
│   └── settings.py                 # Centralized configuration loaded from .env & safe defaults
│
├── data/
│   └── mock_signals.json           # Offline test dataset for zero-cost dry runs
│
├── output/                         # Local previews, generated CSVs, HTML email previews (gitignored)
│   ├── latest_sheet_preview.csv
│   └── latest_email_preview.html
│
├── src/
│   ├── models.py                   # Data models: RawSignal, Opportunity, RadarReport
│   ├── radar.py                    # Core pipeline orchestrator
│   │
│   ├── scrapers/                   # Zero-cost public scrapers
│   │   ├── base.py                 # BaseScraper interface
│   │   ├── reddit.py               # Reddit public discussions (r/FacebookAds, r/ecommerce, etc.)
│   │   ├── google_trends.py        # Google Trends daily RSS feeds
│   │   ├── meta_ad_library.py      # Meta Ad Library search links & active check
│   │   ├── hacker_news.py          # Hacker News top & show JSON API
│   │   ├── product_hunt.py         # Product Hunt Atom/RSS feed
│   │   └── github_trending.py      # GitHub trending projects
│   │
│   ├── scoring/                    # Multi-tier resilient scoring engine
│   │   ├── base.py                 # BaseScorer interface
│   │   ├── prompts.py              # Structured evaluation prompt templates
│   │   ├── gemini.py               # Google AI Studio (Gemini 2.5 Flash) primary scorer
│   │   ├── openrouter.py           # OpenRouter free tier fallback scorer
│   │   ├── mock_scorer.py          # Deterministic offline rule-based scorer
│   │   └── engine.py               # Resilient fallback chain orchestrator
│   │
│   ├── sheets/                     # Google Sheets integration (12 columns)
│   │   ├── base.py                 # Column schema definitions
│   │   ├── client.py               # Live gspread client (supports JSON env string & key file)
│   │   └── mock_client.py          # Dry-run simulator (console table + local CSV/JSON)
│   │
│   └── alerting/                   # Multi-channel notification engine
│       ├── base.py                 # BaseNotifier interface
│       ├── email_notifier.py       # HTML & Plain-text daily SMTP email digest
│       ├── telegram_notifier.py    # Telegram bot notifier stub (ready for token)
│       └── signal_notifier.py      # Signal notifier stub (ready for webhook)
│
├── .gitignore                      # Protects secrets, credentials.json, venv, and outputs
├── requirements.txt                # Lightweight dependency list
├── main.py                         # Production CLI entrypoint
└── run_test.py                     # Single test command to verify all 12 columns & pipeline
```

---

## 🚀 Quickstart & Local Setup

### 1. Clone & Set Up Python Environment

```bash
# Clone the repository
git clone https://github.com/your-username/FBAds.git
cd FBAds

# Create and activate virtual environment
python -m venv .venv

# Windows:
.venv\Scripts\activate

# macOS / Linux:
source .venv/bin/activate

# Install lightweight dependencies
pip install -r requirements.txt
```

### 2. Configure Environment (`.env`)

If you already use this project on another PC, securely copy your existing `.env` file to the project root on this PC. Do not commit or share it publicly. For a fresh setup, create a file named `.env` in the project root and add the settings you need:
```env
# AI Scoring (Optional for dry-run/mock tests, required for live AI scoring)
GEMINI_API_KEY=your_gemini_api_key_here
GEMINI_MODEL=gemini-2.5-flash
OPENROUTER_API_KEY=your_openrouter_key_here

# Google Sheets Configuration
GOOGLE_SHEET_ID=1yHkzeHVN8vHqWZ1ZjDV1ppgUaiLB3cbh7TjzNPU-fJs
GOOGLE_SERVICE_ACCOUNT_FILE=credentials.json

# Daily Email Digest Alerting (SMTP)
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=your_email@gmail.com
SMTP_PASSWORD=your_app_password
EMAIL_FROM=your_email@gmail.com
EMAIL_TO=recipient@example.com
```

> **Google Service Account Note**:
> For local PC development, place your downloaded Google Cloud service account JSON key in the project root as `credentials.json` (it is gitignored).
> For GitHub Actions, paste the full raw JSON string into the GitHub repository secret `GOOGLE_SERVICE_ACCOUNT_JSON`.

---

## 🧪 Single Local Test Command

To verify that scraping, scoring, 12-column Google Sheets formatting, and email alert generation work end-to-end without spending API credits or writing to live sheets, run:

```bash
python run_test.py
```

### What this command verifies:
1. **Mock Signal Ingestion**: Verifies dataset parsing for both Facebook Ads and AI/Tech tracks.
2. **AI Opportunity Scoring**: Computes Demand, Saturation, and Net Opportunity Scores.
3. **12-Column Schema Validation**: Strict assertion verifying all 12 columns, data types, and score ranges.
4. **Mock Sheet Logger**: Formats an ASCII table and generates `output/latest_sheet_preview.csv`.
5. **Email Alert Generator**: Renders rich responsive HTML digest into `output/latest_email_preview.html`.

---

## 🖥️ Running the Production CLI

### Dry-Run with Live Scrapers (Safe Test)
Scrapes live public feeds (Reddit, Google Trends, Meta Ad Library, Hacker News, Product Hunt) and scores opportunities without modifying your live Google Sheet:
```bash
python main.py --dry-run
```

Scan only the **Facebook Ads** track:
```bash
python main.py --dry-run --track facebook_ads --limit 10
```

Scan only the **AI/Tech** track:
```bash
python main.py --dry-run --track ai_tech --limit 10
```

### Live Production Run
Appends new opportunities directly to the live Google Sheet and sends the daily email digest:
```bash
python main.py --live
```

---

## ⚙️ GitHub Actions Automation (Zero-Supervision)

The repository includes a ready-to-run GitHub Actions workflow (`.github/workflows/radar.yml`).

### How to Enable on GitHub:
1. Push your repository to GitHub.
2. In your GitHub repository, navigate to **Settings** > **Secrets and variables** > **Actions**.
3. Add the following repository secrets:
   - `GEMINI_API_KEY`: Your free Gemini API key from Google AI Studio.
   - `OPENROUTER_API_KEY`: *(Optional fallback)* OpenRouter API key.
   - `GOOGLE_SERVICE_ACCOUNT_JSON`: The complete raw JSON content of your Google Cloud Service Account key file.
   - `GOOGLE_SHEET_ID`: `1yHkzeHVN8vHqWZ1ZjDV1ppgUaiLB3cbh7TjzNPU-fJs`
   - `SMTP_USER`: Your email address.
   - `SMTP_PASSWORD`: Your email App Password.
   - `EMAIL_TO`: Target recipient for daily digests.
4. The workflow will run automatically every day at **06:00 UTC** or can be manually triggered via **Actions** > **Opportunity Radar Daily Pipeline** > **Run workflow**.

---

## 🔒 Security & Privacy

- `credentials.json`, `service_account.json`, `.env`, and `output/` are explicitly listed in `.gitignore`.
- Zero proprietary dependencies; built using standard Python 3.11 libraries (`requests`, `beautifulsoup4`, `gspread`, `google-auth`).
- Adheres strictly to the user policy: WhatsApp is disabled; Telegram and Signal stubs are structured for future activation.
