# Agent Instructions — Opportunity-Radar

These rules apply to every IDE and AI assistant working on this
repository (Antigravity, VS Code, ChatGPT, Muse, Claude, Gemini,
and any similar tool, now or in the future). Read `context.md` for
project state and `README.md` for setup. If any file conflicts with
this one on workflow, this file wins — stop and ask the owner.

## Branch policy

- `main` is the stable, protected release branch. Never commit,
  edit, push, force-push, or delete it directly.
- `develop` is the working branch. All development happens here
  first (or on a short-lived feature branch created from `develop`
  for substantial work, merged back into `develop` after testing).
- Only `main` and `develop` are long-lived branches.
- Pushing to `develop` does not require the owner's approval.
  Do the work, test it, push to `develop`, and report what was
  pushed. Ask the owner only in the case of `main` — before
  merging a pull request into `main` — and for the other
  owner-approval items below (deleting a branch, changing
  branch protection or secrets).
- At session start: `git fetch origin`, switch to `develop`, and
  `git pull --ff-only`. If there are uncommitted changes you did
  not make, stop and report them — never stash, reset, or overwrite
  without the owner's approval.
- Local `main` is a mirror only: update it fast-forward from
  `origin/main`, never check it out to work on it. Always finish a
  session checked out on `develop`.

## Values, variables, and configuration

- Do not scatter hard-coded operational values through code or
  workflows. Give every meaningful value a descriptive name and
  one source of truth.
- Owner or deployment choices that may change without changing
  program logic — tracks, source lists, geography, limits,
  thresholds, model names, sheet and worksheet names, hosts,
  ports, and API versions — belong in `config/settings.py` as
  named, environment-backed settings. Keep any default there;
  workflows should pass environment variables, secrets, or
  repository variables instead of repeating defaults. Secrets
  come only from environment variables or GitHub secrets, never
  from literals in code.
- Fixed policy or domain values — score weights and bounds,
  batch sizes, timeouts, truncation limits, retryable status
  codes, endpoint templates, and track or status labels — belong
  in clearly named `UPPER_SNAKE_CASE` constants in the owning
  module, or in a shared constants module when reused.
- A repeated literal is a signal to extract it. Assign meaningful
  intermediate results to descriptive local variables instead of
  embedding unexplained expressions in larger statements.
- The only exceptions are self-evident, one-off literals where a
  name would add no clarity, such as `0` or `1`, simple indexes
  or formatting, protocol syntax, and test fixture data. If a
  value is reused, tunable, policy-bearing, or not obvious from
  context, name it.
- When editing code, extract in-scope magic numbers and strings
  when the change is behavior-preserving. Do not launch an
  unrelated sweeping refactor; report larger cleanup separately
  for the owner's approval.
- Before finishing, review the diff for new magic numbers,
  magic strings, and duplicated defaults. Remove them or be able
  to justify why each remaining literal is self-evident.

## Testing and release

- Run `python run_test.py` (plus any relevant targeted checks)
  before considering a change complete or pushing it.
- Promote to `main` only via a pull request from `develop`, and
  only after the local test and the required GitHub `test` check
  pass.
- Merge that pull request only with the owner's explicit approval.
- After merging, sync `develop` back with `main`, update local
  `main` fast-forward only, and verify both branches.
- Never bypass branch protection, and never change branch
  protection or secrets, or delete a branch, without the owner's
  explicit approval.
- Never commit `.env` files, credentials, or API keys.

## Public code, private production deployment

- This repository is public and is the only copy of the codebase.
  It contains the code, tests, documentation, generic defaults,
  placeholder configuration (`.env.example`), a manual
  dry-run-by-default radar workflow, the CI test workflow, and
  the owner's repository-backup workflow. The backup workflow
  stays in this public repository by owner decision; it is the
  only scheduled run here, and it backs up code/history only,
  never signals, results, or secrets.
- It does not contain the owner's Google Sheet ID or link, API
  keys, Google service-account JSON, email credentials, Dropbox
  credentials, gathered signals, signal-cache state
  (`data/cache/`), run output (`output/`), live results, or
  the schedule and secrets for live production runs. Signal
  collection, AI analysis, sheet appends, alerts, and any
  stored signal/cache state belong to the private deployment
  (or a local gitignored clone) — never commit cache or output
  state here to make it persist. The cache mechanism (code)
  is public so anyone can run their own copy; the cache state
  (data) is private. The main/production cache lives on the
  private side: in the owner's Google Sheet (`SignalState` tab)
  when the private deployment sets `SIGNAL_CACHE_BACKEND=sheets`,
  otherwise in the private deployment's own Actions cache. The
  `SignalState` tab is machine-owned — never edit, sort, or
  repurpose it manually — dry-runs read state but never write it
  on either backend, and a failed state read must disable saving
  for that run rather than overwrite stored state. A local clone
  is a parallel development system, and its local cache is
  disposable development state, not the production cache.
  Cache state must stay structured and bounded: identity and
  momentum metadata only (never raw titles, bodies, URLs, or
  other noisy scraped content), pruned by retention window
  and hard entry cap so it cannot grow bulky. Keep personal deployment values out of
  it: no personal Google Sheet IDs/links, account names, email
  addresses, or keys in code, docs, or workflow defaults. Such
  values come only from a local gitignored `.env` /
  `credentials.json`, or from secrets in the private deployment
  described below. Do not name or link that private deployment
  in this public repository.
- The owner's scheduled live runs execute from a separate,
  owner-managed private deployment (a thin private runner, not
  a second copy of this code). On its schedule it checks out
  this repository's `main` branch fresh, injects the owner's
  secrets as environment variables, runs the pipeline, and
  writes to the owner's Google Sheet. Its logs and artifacts
  stay private. The runner is ephemeral: no local cache,
  `output/`, `.env`, or `credentials.json` file persists
  between runs unless the private deployment itself provides
  private persistent storage for it (for example its own
  Actions cache). Do not work around ephemerality by storing
  state in this public repository.
- Therefore merging to `main` is deploying: the next scheduled
  private run uses the merged code automatically. Changes on
  `develop` or in a local clone do not affect production until
  they are merged to `main` with the owner's approval.
- Agents developing locally do not need to clone, access, or
  edit the private deployment, and must never ask for or handle
  its secret values. They do need to design for it:
  - If a change adds, renames, or makes required any
    environment variable, secret, worksheet, dependency, or
    runtime assumption, say so explicitly in the report and
    pull request: the owner must update the private
    deployment's secrets/workflow before that change merges
    to `main`, or the scheduled run will fail or fall back to
    mock behaviour. Update `README.md` and `.env.example` in
    the same change.
  - Code must run on a fresh Linux GitHub Actions runner
    (Python 3.11, dependencies from `requirements.txt`): no
    Windows-only paths, no interactive steps, and no reliance
    on local cache or files when credentials are supplied via
    environment variables such as
    `GOOGLE_SERVICE_ACCOUNT_JSON`.
  - Do not re-add a schedule, live-result artifact upload, or
    personal defaults to the public workflows. The public
    radar workflow is manual-only and defaults to dry-run, so
    live findings are not exposed in public logs or artifacts.
- Anyone else must be able to run their own copy with their
  own Gemini/OpenRouter API key, their own Google Sheet and
  service account, and their own optional email settings,
  following `README.md`. Keep defaults generic and examples as
  placeholders so that path keeps working.
