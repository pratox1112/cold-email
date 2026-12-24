@Job Search Claude Setup.md

## Local conventions
- Run scripts with the project venv: `.venv\Scripts\python.exe scripts\<name>.py`.
- Personal settings are in `config.json` (gitignored). Template: `config.example.json`.
- Gmail OAuth files live outside the repo in `%USERPROFILE%\.cold-email\` (`credentials.json`, `token.json`).
- API keys are in Windows Credential Manager via `keyring` (service names `hunter-api-key`, `apollo-api-key`, `zerobounce-api-key`, `millionverifier-api-key`, and optional `wiza-api-key`). Set them with `scripts\set_key.py`; never ask for a key in chat.
- `data/`, `roles/` and `resumes/` hold personal data and are gitignored. Never commit them.
- **Never make a real name or email public.** No real contact's name (full, first + initial, or surname), email, or my own details in any tracked file: code, comments, tests, docs, commit messages or PR text. Use placeholders (Jane Doe, jane@acme.com). Contact-type files are gitignored wherever they appear, and `hooks/pre-commit` (enabled with `git config core.hooksPath hooks`) runs `scripts/check_private.py`, which blocks commits containing names or emails from `data/`, `roles/` or `config.json`. Never bypass it with `--no-verify`.
- Per job, in order: `fetch_posting.py URL --track T` → `parse_codex.py <pasted.md> --role-folder <folder>` → people checks (web search only for unfilled slots) → `find_email.py` per pick → write `email_plan.json` → `build_drafts.py <folder>` → `make_draft.py <folder>\drafts.json` → `log_contacts.py <folder> --minutes N` (experiment log) → `schedule_drafts.py` (only when I say "schedule"), then `log_contacts.py <folder>` again.
- `config.json` `lookup_mode` controls `find_email.py`. Default `free_first`: published emails, public GitHub commits and ZeroBounce-checked format guesses first; API keys only when those find no email. Also `zerobounce_only` (never the APIs) and `full`. Say which mode is on in each report.
- `data/email_formats.json` remembers each domain's email pattern; `find_email.py` applies it automatically at 2+ examples.

## Resume tracks (`resumes/<TRACK>.pdf`)
**The user names the track (AI, DS, FDE or MLE) with each job link. Never pick it yourself.** If a job arrives without a track, ask for it; don't guess. What each track emphasises is in `CLAUDE.local.md` (gitignored).

**Facts differ between tracks.** Emails may only use facts from the attached track's PDF. Read the attached PDF before writing each email.
