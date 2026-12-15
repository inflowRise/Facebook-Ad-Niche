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
- A `main` branch protection rule was saved in GitHub on 2026-12-15. The backup branch and independent off-site backup remain separate safeguards; the latter is still pending.

### `main` protection — enabled (2026-12-15)

The saved rule pattern is exactly `main` and applies to one branch. The pre-save configuration screenshot confirmed:

- Require a pull request before merging.
- Require status check **`test`** from `.github/workflows/test.yml` (runs `python run_test.py`).
- Require branches to be up to date before merging.
- Do not allow bypassing the above settings, including by administrators.
- Force pushes are disabled.
- Branch deletion is disabled.
- No approving review is required; this is a solo-maintained repository, and GitHub does not permit self-approval. The owner can inspect and explicitly authorize an AI-assisted PR merge after required checks pass.
- Do not select `run-radar`; it is the scheduled production job, not the PR verification gate.

### Required CI check — verified

The `.github/workflows/test.yml` file on both `main` and `develop` triggers on pull requests targeting `main` / `master`, defines a job named exactly `test`, installs dependencies on Python 3.11, and runs `python run_test.py`. This matches the required `test` status check selected in branch protection.

The latest recorded test workflow run on `main` succeeded on 2026-12-14: https://github.com/inflowRise/Facebook-Ad-Niche/actions/runs/49234717549.

**End-to-end validation still pending:** That successful run was triggered by a push, not a pull request. Use the first PR after protection was enabled to verify the PR-triggered check appears and blocks merging until it passes.

**Step 6 — force-push and deletion protection:** The pre-save screenshot showed `Allow force pushes` and `Allow deletions` unchecked. Record both protections as enabled by the saved rule, based on screenshot evidence. The GitHub integration cannot independently read branch protection (API 403); do not claim API verification. Review at https://github.com/inflowRise/Facebook-Ad-Niche/settings/branches.

**Verification boundary:** The saved rule's existence and `main` pattern were confirmed in the GitHub settings page screenshot. The selected options and required `test` check were confirmed in the pre-save screenshot. The connected GitHub integration has not independently verified the rule details through the branch-protection API.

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

### Step 7 — Independent automated backup (Dropbox; setup pending)

Workflow: `.github/workflows/backup.yml` merged into `main` via PR #1 on 2026-12-15.

Intended behavior after merged to `main` and configured:
- Run daily at 02:17 UTC (08:17 Bangladesh time), on pushes to `main`, and via manual dispatch.
- Checkout full Git history, create a Git bundle of available refs, verify it, and upload it to the Dropbox app folder.
- Use least-privilege GitHub Actions permission `contents: read`.
- Read Dropbox credentials only from repository Actions secrets and refresh the Dropbox access token at runtime.

Required user setup:
1. Create a Dropbox API app with **App folder** access.
2. Enable OAuth scope `files.content.write`.
3. Obtain an OAuth refresh token through Dropbox OAuth 2 authorization-code flow with `token_access_type=offline`. A short-lived access token is not sufficient for scheduled runs.
4. Add repository Actions secrets: `DROPBOX_APP_KEY`, `DROPBOX_APP_SECRET`, and `DROPBOX_REFRESH_TOKEN`.
5. Merge the workflow to `main`; run it manually once and verify the resulting bundle exists in Dropbox.

References: https://developers.dropbox.com/oauth-guide and https://www.dropbox.com/developers/documentation/http/documentation#files-upload.

**Status (2026-12-15):** Workflow is active on `main`. The first run created and verified the Git bundle, then failed at Dropbox upload with HTTP 400. A follow-up change is being prepared to expose Dropbox's structured error response safely for diagnosis. Do not claim independent backup is operational until a successful workflow run and uploaded bundle are verified.

**Scope:** Git bundle covers committed Git history and refs fetched by the workflow. It excludes local ignored/untracked files (including `.env` and `credentials.json`), GitHub Actions secrets, external Google Sheets/email data, and Git LFS objects. Back up those separately and securely. This is not a full application/data backup.

Restore a downloaded bundle with:

```bash
git clone Facebook-Ad-Niche-YYYYMMDDTHHMMSSZ-SHA-runID.bundle Facebook-Ad-Niche
cd Facebook-Ad-Niche
git branch -a
```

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
