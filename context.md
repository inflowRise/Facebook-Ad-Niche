# Project Context: Facebook Ads Niche & AI/Tech Opportunity Radar

> **Purpose of this file:** Give future AI/agent sessions (and yourself) instant, portable project context across PCs, since Antigravity chat history is stored locally per machine. Keep this file free of actual API keys or credentials.

---

## 1. Project Summary

A portable, zero-cost-first pipeline that discovers unsaturated **Facebook Ads** e-commerce niches and **AI/Tech** opportunities, scores them, logs them to two track-specific 11-column Google Sheet tabs (`FacebookAd` and `Tech`), and sends daily SMTP HTML email digests.

- **Repository:** `https://github.com/inflowRise/Facebook-Ad-Niche` (Public, branch `main`)
- **Target Python Version:** `3.11` (virtual environment in `.venv/`, gitignored)
- **Git Author:** `InflowRise` (use the local Git identity configured on each PC)

> Do not store personal email addresses in this file. If an email address is needed for Git or SMTP setup and is not already configured locally, ask the user for it.

---

## 2. Multi-PC Development Workflow

This repository is developed alternately from two Windows PCs (**institution PC** and **home desktop**).

- **Start of session:** `git pull --rebase` (and `.\.venv\Scripts\pip.exe install -r requirements.txt` if `requirements.txt` changed).
- **End of session:** `git status`, `git add -A`, `git commit -m "..."`, `git push`.
- **Gitignored / local per PC (never commit):**
  - `.env` — live API keys and runtime configuration; securely copy the existing file between PCs when needed. It is gitignored and must never be committed.
  - `credentials.json` — Google Cloud Service Account key for Google Sheets
  - `.venv/` — Python 3.11 virtual environment (recreated per PC)
  - `output/` — generated CSV/JSON/HTML previews

---

## 3. Architecture & Key Files

### Entrypoints
- `main.py` — Production CLI supporting `--dry-run`, `--live`, `--mock`, `--track {all,facebook_ads,ai_tech}`, `--send-alert`, and `--limit`.
- `run_test.py` — Offline end-to-end test using `data/mock_signals.json` and deterministic mock scoring; validates all 11 Google Sheet columns (per track) and generates local previews.

### Configuration
- `config/settings.py` — Loads `.env` via `python-dotenv`. Key defaults in code:
  - `GEMINI_MODEL`: `gemini-3-flash-preview`
  - `OPENROUTER_MODEL`: `meta-llama/llama-3.3-70b-instruct:free`
  - `GOOGLE_SHEET_ID`: `1yHkzeHVN8vHqWZ1ZjDV1ppgUaiLB3cbh7TjzNPU-fJs`
  - `GOOGLE_SHEET_WORKSHEET`: `FacebookAd` (fallback tab)
  - `GOOGLE_SHEET_FACEBOOK_WORKSHEET`: `FacebookAd`
  - `GOOGLE_SHEET_TECH_WORKSHEET`: `Tech`
  - `MIN_NET_SCORE_ALERT`: `5.0`
  - `MAX_OPPORTUNITIES_PER_RUN`: `15`

### Pipeline Modules (`src/`)
- `src/models.py` & `src/radar.py` — Data models (`RawSignal`, `Opportunity`, `RadarReport`) and main `OpportunityRadar` orchestrator.
- `src/scrapers/` — Public feed scrapers: `reddit.py`, `google_trends.py`, `meta_ad_library.py`, `hacker_news.py`, `product_hunt.py`, `github_trending.py` (plus `base.py`).
- `src/scoring/` — Fallback chain (`engine.py`): `gemini.py` (primary) -> `openrouter.py` (fallback) -> `mock_scorer.py` (offline rule-based fallback), using `prompts.py`.
- `src/sheets/` — 11-column per-track schema (`base.py`), live `gspread` client (`client.py`, routes `Facebook Ads` -> `FacebookAd` and `AI/Tech` -> `Tech`, auto-expands Google Sheets Tables, accepts `credentials.json` or `GOOGLE_SERVICE_ACCOUNT_JSON`), and `mock_client.py`.
- `src/alerting/` — `email_notifier.py` (live SMTP digest), plus `telegram_notifier.py` and `signal_notifier.py` (stubs). WhatsApp is intentionally omitted/disabled.

---

## 4. Environment Variables & Secrets Reference

### Local `.env` Keys (No Values Stored Here)
- **AI Scoring:** `GEMINI_API_KEY`, `GEMINI_MODEL`, `OPENROUTER_API_KEY`, `OPENROUTER_MODEL`
- **Google Sheets:** `GOOGLE_SHEET_ID`, `GOOGLE_SHEET_WORKSHEET`, `GOOGLE_SERVICE_ACCOUNT_FILE` (`credentials.json`)
- **Email Alerts:** `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `EMAIL_FROM`, `EMAIL_TO`
- **Telegram (Stub):** `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`
- **Pipeline Controls:** `RADAR_TRACKS`, `MIN_NET_SCORE_ALERT`, `MAX_OPPORTUNITIES_PER_RUN`, `DRY_RUN`, `MOCK_MODE`

### GitHub Actions Workflows (`.github/workflows/`)
- `test.yml` — Runs `python run_test.py` on push/PR to `main`/`master` and manual `workflow_dispatch`.
- `radar.yml` — Scheduled daily at `06:00 UTC` (`12:00 PM` local) plus manual `workflow_dispatch` (`dry_run`, `track`).
  - Secrets referenced by `radar.yml`: `GEMINI_API_KEY`, `OPENROUTER_API_KEY`, `GOOGLE_SERVICE_ACCOUNT_JSON` (raw JSON contents of `credentials.json`), `GOOGLE_SHEET_ID`, `GOOGLE_SHEET_WORKSHEET`, `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `EMAIL_FROM`, `EMAIL_TO`.

---

## 5. Standard Verification Commands

```powershell
# Offline schema & mock pipeline check (safe, zero network/API cost)
.\.venv\Scripts\python.exe run_test.py

# Live scrapers + scoring in dry-run mode (no live Sheet write or email send)
.\.venv\Scripts\python.exe main.py --dry-run
```

> **Note for automated runs:** When `radar.yml` is active with secrets, it runs `--live` daily at `06:00 UTC`. Prefer `--dry-run` locally during development so test runs do not append extra rows to the live sheet or send extra digest emails.

---

## 6. Project Roadmap & Task List

### ✅ Completed
- [x] **Multi-track routing:** Opportunities are now split into `FacebookAd` and `Tech` tabs.
- [x] **Schema Optimization:** Reduced to 11 columns (Track is now implicit via the tab).
- [x] **Table Auto-Expansion:** Google Sheets "Tables" now auto-expand to include new rows, preserving formatting.
- [x] **GitHub Actions Integration:** Full CI/CD for daily runs and testing.

### 🚀 Upcoming / Ideas
- [ ] **Niche Research Pipeline Optimization (Intelligence SIGINT):**
    - **Signal Ingestion:** Transition from RSS/Scraping to native API integrations where possible (Reddit PRAW, official Trends API) to capture high-fidelity metadata (engagement rates, sentiment, velocity).
    - **Multi-Stage AI Reasoning Chain:** Implement a "Think-Refine-Score" architecture. Use a heavyweight LLM (Gemini Pro / Llama 3 70B) for deep qualitative analysis of signals, followed by a specialized agent to perform quantitative scoring and competitive cross-referencing.
    - **Cross-Source Validation:** Automatically correlate signals across platforms (e.g., a trending topic on Reddit cross-referenced with Google Trends volume and Meta Ad Library density) before it reaches the final log.
    - **Contextual Competitive Analysis:** Feed real-time competitor ad copies/hooks directly into the AI prompt to generate "Gap-Filling" execution strategies that are mathematically distinct from existing incumbents.

- [ ] **AI-Specific Tech Scrapers:** Add specialized scraping for AI-tool-as-a-service gaps (searching for "is there an AI that..." on Reddit/HN).
- [ ] **Historical Performance Tracking:** A way to mark "Winner" niches in the Google Sheet and have the AI learn from them.
- [ ] **Local Dashboard:** A simple Streamlit interface to view the `output/` previews and historical data without opening Google Sheets.
- [ ] **Email Digest Branding:** Improve the HTML template in `src/alerting/email_notifier.py` with better CSS and actionable CTAs.
- [ ] **Direct Meta Ad Library Deep-Links:** Update `src/scrapers/meta_ad_library.py` to generate links that pre-filter for the specific niche keywords.
