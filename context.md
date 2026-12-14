# Project Context: Facebook Ads Niche & AI/Tech Opportunity Radar

> **Purpose:** Portable working context for future AI/agent sessions and development across PCs. Keep this file free of API keys, credentials, and personal email addresses.

## 1. Project Summary

A portable, zero-cost-first pipeline for discovering emerging, currently under-served **Facebook Ads e-commerce niches** and **AI/Tech opportunities**. It collects public signals, scores opportunities, logs them to track-specific Google Sheet tabs (`FacebookAd` and `Tech`), and can send daily SMTP email digests.

- **Repository:** https://github.com/inflowRise/Facebook-Ad-Niche
- **Default branch:** `main`
- **Python:** 3.11
- **Git author:** Use the local Git identity configured on each PC.

## 2. Branching, Backup & Release Safety

### Branch roles (safeguards rollout: 2026-12-14)

| Branch | Role | Handling |
|---|---|---|
| `main` | Stable release branch | Avoid routine direct commits; promote reviewed, tested work |
| `develop` | Shared integration branch | Default destination for ongoing local and AI-assisted development |
| `backup/main-2026-12-14` | Immutable-intent baseline snapshot | Preserve; never develop on this branch |

- The backup branch was created from the exact original `main` commit: `bb2f7426511c02d0f43ed9d76f6ecf7b5cb4c04a`.
- Backup URL: https://github.com/inflowRise/Facebook-Ad-Niche/tree/backup/main-2026-12-14
- The backup and `main` were verified at the same commit when the snapshot was created.
- This backup is in the same repository. It protects against accidental code changes but not repository deletion or loss of GitHub access; an independent backup is still a future safeguard.
- `develop` is created from `main` as the integration branch. Keep it current with deliberate merges; do not reset it casually.
- Branch protection and automated external backups are not yet configured as of 2026-12-14. The GitHub connector used during the safeguards work has no branch-protection write operation; its read request returned 403. Treat protection as OFF until manually saved and verified in GitHub.

### Intended `main` protection (pending manual configuration)

Configure a branch protection rule for `main` with:

- Require a pull request before merging.
- Do not require an approving review count: this is a solo-maintained repository, and GitHub does not permit self-approval. The owner should inspect the PR and explicitly authorize the merge.
- Require status check **`test`** from `.github/workflows/test.yml` (the job runs `python run_test.py`).
- Require branches to be up to date before merging, if available.
- Disable force pushes and branch deletion.
- Enforce the rule for administrators, but retain the owner's ability to merge a reviewed PR after checks pass.
- Do not select `run-radar`; it is the scheduled production job, not the PR verification gate.

**Current status:** Not enabled. The connected GitHub integration cannot write branch-protection settings, and the protection read endpoint returned 403. Configure at https://github.com/inflowRise/Facebook-Ad-Niche/settings/branches and verify the saved rule there. Do not tell agents that `main` is protected until verified.

### Required agent / developer behavior

1. Inspect `git status` and fetch remote refs before editing.
2. Do not commit routine work directly to `main` or to the dated backup branch.
3. Work on `develop` or create a focused feature branch from `develop`.
4. Run the offline test and relevant targeted checks; inspect the diff before committing.
5. When branch protection is enabled, propose changes to `main` through a PR. An authorized user may explicitly instruct an AI agent to prepare and merge the PR after review and required CI checks pass. Do not bypass required protections or force-push to `main`.
6. Never modify the dated backup branch.

### Local branch setup / sync

```bash
git fetch origin
git switch develop
git pull --ff-only origin develop
```

For a substantial isolated task:

```bash
git switch -c feature/short-description
```

After making and verifying changes:

```bash
python run_test.py
git status
git diff
git add -A
git commit -m "Describe the change"
git push -u origin HEAD
```

### Recovery

Prefer a reviewed revert or recovery PR. The backup reference is `backup/main-2026-12-14`. Resetting `main` to it and force-pushing rewrites shared history; treat that as emergency-only, first checking whether newer commits or work must be preserved.

## 3. Multi-PC Development Workflow

The project is developed alternately from two Windows PCs (institution PC and home desktop).

- At session start: `git fetch origin`, then switch to `develop` and pull with `--ff-only`.
- At session end: test, inspect changes, commit, and push the working branch.
- Gitignored / local per PC (never commit):
  - `.env` — API keys and runtime configuration; transfer securely between PCs if required.
  - `credentials.json` — Google Cloud Service Account key.
  - `.venv/` — Python 3.11 virtual environment.
  - `output/` — generated previews and runtime output.

## 4. Architecture & Key Files

### Entrypoints
- `main.py` — CLI supporting `--dry-run`, `--live`, `--mock`, `--track {all,facebook_ads,ai_tech}`, `--send-alert`, and `--limit`.
- `run_test.py` — Offline test using `data/mock_signals.json` and deterministic mock scoring.

### Configuration
- `config/settings.py` — Loads local `.env`; do not store secret values in this context file.
- Google Sheet ID and runtime defaults are configured in code or environment; verify the current source before changing assumptions.

### Pipeline Modules
- `src/models.py` and `src/radar.py` — Data models and pipeline orchestration.
- `src/scrapers/` — Public-signal collectors (Reddit, Google Trends, Meta Ad Library, Hacker News, Product Hunt, GitHub Trending).
- `src/scoring/` — Gemini primary scorer, OpenRouter fallback, and deterministic mock scorer.
- `src/sheets/` — Google Sheets schema, live client, and mock client.
- `src/alerting/` — Email notifier and optional Telegram / Signal stubs. WhatsApp is intentionally disabled/omitted.

## 5. Environment Variables & Secrets Reference

Keep values out of this file. Relevant variable names include:

- AI: `GEMINI_API_KEY`, `GEMINI_MODEL`, `OPENROUTER_API_KEY`, `OPENROUTER_MODEL`
- Google Sheets: `GOOGLE_SHEET_ID`, `GOOGLE_SHEET_WORKSHEET`, `GOOGLE_SERVICE_ACCOUNT_FILE`, `GOOGLE_SERVICE_ACCOUNT_JSON`
- Email: `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `EMAIL_FROM`, `EMAIL_TO`
- Pipeline: `RADAR_TRACKS`, `MIN_NET_SCORE_ALERT`, `MAX_OPPORTUNITIES_PER_RUN`, `DRY_RUN`, `MOCK_MODE`

### GitHub Actions
- `.github/workflows/test.yml` — Offline CI verification.
- `.github/workflows/radar.yml` — Scheduled daily run and manual dispatch. Check the workflow file for current schedule and secret usage before changing it.

## 6. Standard Verification Commands

```powershell
# Offline schema and mock pipeline check
.\\.venv\\Scripts\\python.exe run_test.py

# Live scrapers and scoring without live Sheet writes or email sends
.\\.venv\\Scripts\\python.exe main.py --dry-run
```

Use dry-run for development. A live run may append to the Google Sheet and send email.

## 7. Roadmap

- Improve signal ingestion quality and metadata.
- Add multi-stage AI reasoning and quantitative scoring.
- Cross-validate demand signals across independent sources and measure velocity.
- Improve competitive analysis using Meta Ad Library evidence.
- Explore historical outcome feedback, dashboarding, and email digest UX.

Update this roadmap as implementation decisions are made; distinguish implemented features from ideas.
