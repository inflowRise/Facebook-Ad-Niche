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
- This repository is public. Keep personal deployment values out of
  it: no personal Google Sheet IDs/links, account names, email
  addresses, or keys in code, docs, or workflow defaults. Such
  values come only from environment variables or secrets in the
  private deployment that runs the schedule.
