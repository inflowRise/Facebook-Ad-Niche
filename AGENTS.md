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
- At session start: `git fetch origin`, switch to `develop`, and
  `git pull --ff-only`. If there are uncommitted changes you did
  not make, stop and report them — never stash, reset, or overwrite
  without the owner's approval.
- Local `main` is a mirror only: update it fast-forward from
  `origin/main`, never check it out to work on it. Always finish a
  session checked out on `develop`.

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
