# cold-email

A small toolkit for job-search cold outreach from Gmail. Give it a job posting link and the name of the resume to attach; it fetches the posting, helps pick the right people at the company, finds and verifies their work email addresses, writes short emails, saves them as **Gmail drafts** with the resume attached, and (only when you ask) schedules them to send.

It was built to be driven by [Claude Code](https://claude.com/claude-code): `CLAUDE.md` loads the playbook in `Job Search Claude Setup.md`, and Claude runs the scripts step by step. Every step is also a plain Python script you can run yourself.

```
job link + resume track
   │
   ├─ fetch_posting.py    posting text, flags (visa, years, on-site), company email domain
   ├─ parse_codex.py      candidate people (from a Codex/ChatGPT research table, see docs/codex-people-prompt.md)
   ├─ find_email.py       published email → GitHub commits → verified format guess → paid APIs (fallback only)
   ├─ build_drafts.py     emails from a short plan, checked by validate_draft.py
   ├─ make_draft.py       Gmail drafts with the resume attached (never sends)
   ├─ log_contacts.py     one row per candidate in data/experiments.csv
   └─ schedule_drafts.py  labels drafts with a send time; the Apps Script scheduler sends them
```

## What it never does

- **Never sends email from Python.** The Gmail scopes are `gmail.compose` and `gmail.modify` only. Sending happens in your own Google Apps Script project, and only for drafts you labelled for a time.
- **Never logs in to or fetches LinkedIn.**
- **Never probes mail servers (SMTP).** Addresses are checked through verification APIs.
- **Never puts an unverified guess in the To field** without your OK; such drafts are left with To empty.
- **Never commits personal data.** `config.json`, `data/`, `roles/`, `resumes/` and `CLAUDE.local.md` are gitignored. API keys live in the OS keychain, OAuth files outside the repo.

## Requirements

- Python 3.11 or newer. Developed and tested on Python 3.13, Windows 11 only.
- A Gmail account to send from, and a free Google Cloud project for the Gmail API.
- Optional, free tiers: API keys for [Hunter](https://hunter.io), [Apollo](https://www.apollo.io), [ZeroBounce](https://www.zerobounce.net), [MillionVerifier](https://www.millionverifier.com). Without them the tool still works for people with published or verifiable addresses.

Commands below are for Windows PowerShell. macOS and Linux are untested but should work: use `.venv/bin/python` instead of `.venv\Scripts\python.exe` and `/` in paths. Keys go to the platform keychain through `keyring` (Windows Credential Manager, macOS Keychain, or Secret Service on Linux).

## Setup

### 1. Clone and install

```powershell
git clone https://github.com/pratox1112/cold-email.git
cd cold-email
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m pytest -q          # all tests should pass; no network needed
git config core.hooksPath hooks                 # turn on the privacy check before every commit
```

The `hooks/pre-commit` check runs `scripts/check_private.py`. It reads the real names and emails in your gitignored `data/`, `roles/` and `config.json` and blocks any commit that contains them. If you fork this repo publicly, keep it on: contact names and emails should never be committed.

### 2. Your settings and resumes

```powershell
copy config.example.json config.json
mkdir resumes
```

Edit `config.json`:

| Key | What to put |
|---|---|
| `first_name`, `last_name`, `gmail` | Your name and the Gmail address you send from |
| `timezone` | IANA name, e.g. `America/New_York`. Send times are in this zone. |
| `resume_tracks` | One entry per resume, e.g. `"MLE": "resumes/MLE.pdf"`. These names are what you pass as `--track`. |
| `word_count_min`, `word_count_max` | Email body length limits (default 100 to 190 words) |
| `experience_line`, `relocation_line` | Two sentences reused in every email. `{city}` is filled from the posting. |
| `caps_per_company_per_date` | Most paid lookups per company per day, per service |
| `lookup_mode` | `free_first` (default), `zerobounce_only` or `full`; see [Email lookup](#email-lookup) |

Put each resume PDF at the path you gave it. The opening line, the closing ask and the banned phrases are fixed in `scripts/validate_draft.py` (`OPENING`, `ASK_RECRUITER`, `ASK_MANAGER`, `BANNED`); edit them there if you want different wording.

### 3. Gmail API access (once, about 10 minutes)

Follow **Phase 0** in [docs/gmail-setup.md](docs/gmail-setup.md): create a Google Cloud project, enable the Gmail API, set the OAuth consent screen to *External / Testing* with yourself as a test user, create a **Desktop app** OAuth client, and save its JSON as `%USERPROFILE%\.cold-email\credentials.json` (outside the repo). Then:

```powershell
.venv\Scripts\python.exe scripts\gmail_check.py
```

A browser opens for consent (Google warns the app is unverified; it is your own). The check prints your address and `matches_config: true`. In Testing mode the login expires every 7 days; the scripts reopen the browser when it does.

### 4. API keys (optional)

Each key is typed at a hidden prompt and stored in the OS keychain, never in a file:

```powershell
.venv\Scripts\python.exe scripts\set_key.py hunter
.venv\Scripts\python.exe scripts\set_key.py apollo
.venv\Scripts\python.exe scripts\set_key.py zerobounce
.venv\Scripts\python.exe scripts\set_key.py millionverifier
.venv\Scripts\python.exe scripts\set_key.py hunter --check      # stored or not
.venv\Scripts\python.exe scripts\hunter_lookup.py account       # remaining quota
.venv\Scripts\python.exe scripts\zerobounce_verify.py --credits
```

Apollo needs a **master** API key for people endpoints. MillionVerifier's free credits are granted only after you connect an email-marketing integration in its dashboard. `wiza` is also supported as a manual last resort.

### 5. The send scheduler (Google Apps Script)

Gmail's own "Schedule send" isn't available through the API, so sending is done by a script in your Google account that runs every 5 minutes and sends drafts labelled `sched/YYYY-MM-DD_HHMM` once that time has passed. Follow **Phase 2** in [docs/gmail-setup.md](docs/gmail-setup.md):

1. Create a project at script.google.com and paste [apps_script/scheduler.gs](apps_script/scheduler.gs).
2. Project Settings: set the time zone to match `config.json`. For a first test, add the script property `ALLOWED_TO` = your own address.
3. Run `setup` once (creates a log sheet), then add a time-driven trigger for `checkScheduled` every 5 minutes.
4. Test with `make_draft.py --test-to-self` and `schedule_drafts.py`, then **delete `ALLOWED_TO`** so real emails can go out.

Script properties: `PAUSED=true` stops all sending; `DAILY_CAP` (default 40) limits sends per day. Drafts more than 2 hours late are marked `outreach/missed` instead of sent. Scheduled emails do not appear in Gmail's "Scheduled" tab; they stay in Drafts with their `sched/...` label until sent.

## Running one job

Each job gets a folder `roles/<date>/<Company - Title>/`. With Claude Code, paste the job link and the track name and Claude runs these steps; by hand:

```powershell
# 1. Fetch the posting (Ashby, Greenhouse, Lever, Workday, SmartRecruiters, Oracle HCM; else plain HTML)
.venv\Scripts\python.exe scripts\fetch_posting.py "<job url>" --track MLE
#    add --company "Name" or --domain example.com if the ATS gets them wrong

# 2. Candidate people: paste the research table into a file, then
.venv\Scripts\python.exe scripts\parse_codex.py people.md --role-folder "roles\<date>\<Company - Title>"

# 3. One lookup per person you pick
.venv\Scripts\python.exe scripts\find_email.py --name "Jane Doe" --company "Acme" --domain acme.com `
    --employer-type large_company --date "<date>" [--published-email x@acme.com] `
    [--format first.last --format-evidence 2] [--max-credits 2]

# 4. Write roles\<...>\email_plan.json (format at the top of scripts\build_drafts.py), then
.venv\Scripts\python.exe scripts\build_drafts.py "roles\<date>\<Company - Title>"

# 5. Save Gmail drafts (never sends) and log the experiment
.venv\Scripts\python.exe scripts\make_draft.py "roles\<date>\<Company - Title>\drafts.json"
.venv\Scripts\python.exe scripts\log_contacts.py "roles\<date>\<Company - Title>"

# 6. Only when you decide to send
.venv\Scripts\python.exe scripts\schedule_drafts.py --company "Acme" --at "2026-12-21 09:00" [--stagger 10]
.venv\Scripts\python.exe scripts\schedule_drafts.py --list
.venv\Scripts\python.exe scripts\schedule_drafts.py --verify      # after sending: confirm against Sent
```

`--employer-type` is one of: `big_tech`, `large_company`, `large_startup`, `small_startup`, `hospital_academic_lab`, `hospital_enterprise`, `university`, `pharma_biotech`, `gov_contractor`, `government`, `agency_staffing`, `unknown`. It sets the order of the paid finders (Hunter first for universities, hospitals and pharma; Apollo first otherwise).

## Email lookup

`find_email.py` tries, in order, and stops at the first address that passes:

1. **Published address** (`--published-email`, e.g. a paper's corresponding author or a team page). Used without spending a check.
2. **Public GitHub commits** (`github_emails.py`, automatic): an address at the company's domain committed under the person's name. Personal and noreply addresses are dropped.
3. **Format guess**, only with 2+ known examples of the domain's format (`--format`, or learned automatically into `data/email_formats.json`), and only if a verifier says `valid`.
4. **Paid finders** (Hunter Email Finder, Apollo), then verification.

| `lookup_mode` | Steps used | Verifiers |
|---|---|---|
| `free_first` (default) | 1 to 3; step 4 only if 1 to 3 found nothing | ZeroBounce in the free stage; then MillionVerifier and Hunter verify |
| `zerobounce_only` | 1 to 3 | ZeroBounce only |
| `full` | 1 to 4 | ZeroBounce, MillionVerifier, Hunter verify |

Catch-all domains are accepted only when two independent sources return the same address. Every paid call is written to a ledger (`data/<service>_ledger.csv`) before it is made, results are cached in `data/cache/`, and per-company daily caps apply. Commit data can be years old, so current employment should be confirmed separately (a recent paper, team page or company blog).

## Experiment log

`log_contacts.py <role folder>` writes one row per candidate (picked or not) to `data/experiments.csv`: where the person came from, how the email was found, verification status, credits, draft and send status. Rerun it after scheduling or sending; it updates rows and never clears values you filled in.

```powershell
.venv\Scripts\python.exe scripts\log_contacts.py --set "Jane Doe" --company "Acme" replied=Y reply_quality=positive
.venv\Scripts\python.exe scripts\log_contacts.py --summary    # totals by method, source, employer type, contact type
```

## Where things live

| Path | Contents | In git |
|---|---|---|
| `scripts/` | All tools | yes |
| `apps_script/scheduler.gs` | The Gmail send scheduler | yes |
| `tests/` | Tests, all HTTP mocked | yes |
| `docs/` | Gmail setup, source research, people-finding design, research-prompt template | yes |
| `Job Search Claude Setup.md`, `CLAUDE.md` | The playbook Claude Code follows | yes |
| `config.json`, `CLAUDE.local.md` | Your settings and personal notes | no |
| `resumes/` | Resume PDFs | no |
| `roles/` | One folder per job: posting, contacts, email plan, drafts | no |
| `data/` | Contacts log, lookup log, experiments, ledgers, caches, learned email formats | no |
| `%USERPROFILE%\.cold-email\` | OAuth `credentials.json` and `token.json` | no |
| OS keychain | API keys (`<service>-api-key`) | no |

## Known limits

- Gmail OAuth in Testing mode needs a fresh login every 7 days.
- Sends go out up to about 5 minutes after the set time (the trigger interval).
- Unauthenticated GitHub search allows about 10 searches a minute.
- The free verifier tiers are small (a few ZeroBounce credits, Hunter's 100 verifications a month); `free_first` spends them only on guesses.
- People-finding itself is not automated: candidates come from a research table you paste (see [docs/codex-people-prompt.md](docs/codex-people-prompt.md)) plus free web sources, reviewed before any lookup.
