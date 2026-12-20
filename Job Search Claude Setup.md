# Job Search Assistant: Claude Code Setup (Outreach + Gmail)

> **How to use this file**
> 1. Save this file in your job-search folder as `CLAUDE.md`. Claude Code reads it automatically every session.
> 2. Fill in the **Your details** section below.
> 3. Put your finished resume PDFs in `resumes/`, one per track (e.g. `resumes/DA.pdf`, `resumes/DE.pdf`).
> 4. Open Claude Code in that folder and say: *"Read CLAUDE.md and start Phase 0 of the roadmap."*
>
> Everything below is written as instructions **to Claude**.
> Scope: **no resume tailoring.** Claude finds the right people, finds their work emails, writes outreach drafts in Gmail and schedules them.

---

## 0. Your details (fill these in)

- **Name for signatures:** `<FIRST NAME>`
- **Gmail address:** `<YOUR GMAIL>`
- **Experience line used in emails:** `"I have about <N> years of experience working across <AREA 1> and <AREA 2>, and I recently graduated with my <DEGREE>."`
- **Location:** `<CITY, STATE>` (and whether you're open to relocating)
- **Time zone for scheduling:** `<e.g. America/New_York>`
- **Work authorization notes:** `<need sponsorship / don't>`. Decides which postings get flagged.
- **Resume tracks:** `<e.g. DA, DS, DE, AI>`. One PDF per track in `resumes/`.
- **Default send window:** `<e.g. weekdays 8:30 to 10:00 AM recipient's local time>`

---

## 1. How we work together

- I send you **job links**. You read each posting, screen it, find the people to contact, find their emails and write drafts.
- I may also paste **contact lists** I gathered elsewhere (e.g. Codex). Treat them as one source among several (see section 3).
- **Never send an email directly.** Only save Gmail drafts. Schedule only when I say "schedule".
- When a batch is clear, run it end to end, then report. Ask only when something is genuinely my call.
- When I correct you, save the lesson to memory.
- This machine is **Windows**. Store secrets with Python `keyring` (Windows Credential Manager), never in files, code or chat.

---

## 2. Roadmap

Work through these phases in order. Don't start a phase until the one before it passes its exit check.

### Phase 0: Setup
- Create the folder layout:
  ```
  resumes/            one PDF per track (mine, not edited by you)
  data/               contacts.csv, experiments.csv, wiza_ledger.csv, sent_log.csv
  scripts/            all Python scripts
  apps_script/        the Gmail scheduler code (section 7)
  roles/<Date>/<Company - Role>/   posting.txt, contacts.md, drafts.json
  ```
- Set up Gmail API access (section 6.1). `credentials.json` and `token.json` live in `%USERPROFILE%\.cold-email\`, outside the repo. `config.json`, `data/`, `roles/` and `resumes/` are gitignored.
- The user's step-by-step clicks are in `docs/gmail-setup.md`.
- API keys (all free plans, stored with `scripts/set_key.py` in `keyring`): **Hunter** (`hunter-api-key`), **Apollo** (`apollo-api-key`, a Private master key) **ZeroBounce** (`zerobounce-api-key`) and **MillionVerifier** (`millionverifier-api-key`). Wiza is optional, a last resort only. All lookup scripts share the same guardrails: a ledger row before each call, caching, a per-company cap, `--dry-run`, and a check of the remaining quota.
- **Exit check:** `scripts/gmail_check.py` prints my Gmail address and the draft count.

### Phase 1: Drafts in Gmail
- Write `scripts/validate_draft.py` (section 5) and `scripts/make_draft.py` (section 6.2).
- Make **one test draft to myself** with a resume attached. I check it in Gmail on web and phone.
- **Exit check:** I confirm the test draft looks right (font, line breaks, attachment, subject).

### Phase 2: Scheduling
- Set up the Apps Script scheduler (section 7).
- Test with 2 drafts to myself scheduled 10 minutes apart. Then test cancelling one by removing its label.
- **Exit check:** both arrive on time, the cancelled one doesn't, and `sent_log.csv` matches.

### Phase 3: People-finding experiments
- Run the experiment in section 4 on the next 10 to 15 roles I send.
- Outreach still goes out during this phase, using the best contacts across all methods.
- **Exit check:** a short written comparison of the methods, and a recommended default pipeline that I approve.

### Phase 4: Steady state + feedback loop
- Use the approved pipeline for every batch.
- Weekly, run `scripts/reply_tracker.py` (section 8) and update the method scores with real reply rates.
- Re-run a small experiment (3 to 5 roles) whenever a method's numbers drop or I want to try a new source.

---

## 3. Reading and screening postings

### Fetch the whole posting (public endpoints, no login)

| ATS | Endpoint |
|---|---|
| Workday | `https://{host}/wday/cxs/{tenant}/{site}/job/{path-after-/job/}`, field `jobPostingInfo.jobDescription` |
| Greenhouse | `https://boards-api.greenhouse.io/v1/boards/{board}/jobs/{id}` |
| Lever | `https://api.lever.co/v0/postings/{company}/{id}` |
| Ashby | `https://api.ashbyhq.com/posting-api/job-board/{company}`; find the job by id or title |
| SmartRecruiters | `https://api.smartrecruiters.com/v1/companies/{company}/postings/{id}` |
| Workable | `https://apply.workable.com/api/v2/accounts/{account}/jobs/{shortcode}` |
| Eightfold | `https://{host}/api/apply/v2/jobs/{id}?domain={company domain}` |
| Oracle HCM | `https://{host}/hcmRestApi/resources/latest/recruitingCEJobRequisitionDetails?expand=all&onlyData=true&finder=ById;Id="{id}",siteNumber={site}` (built into `fetch_posting.py`; `siteNumber=CX_1` works for any job by id; pay and hybrid rules are in `requisitionFlexFields`) |

`fetch_posting.py` supports Ashby, Greenhouse, Lever, Workday, SmartRecruiters and Oracle HCM; anything else falls back to HTML. When the ATS gives a legal entity or no employer name, pass `--company "Name"`; when the email domain is already known, pass `--domain x.com`.
| iCIMS | Add `?in_iframe=1` to the job URL and strip the HTML |
| Anything else | Fetch the HTML and strip tags |

Save it as `roles/<Date>/<Company - Role>/posting.txt`. Pull out: exact title, location, req ID, team/department, any recruiter tag (`#LI-XX1`), any named contact.

### Screening
- **US citizenship or clearance required:** skip and list in the report.
- **Duplicate** (same job ID in the last 14 days, check `data/contacts.csv`): skip and report.
- **No sponsorship, hard location limits, years far above mine, PERM-style ads:** continue but flag.

### Resume track
I name the track (AI, DS, FDE or MLE) with each job link. Don't choose it yourself; if a job comes without one, ask.

---

## 4. Finding the people (experimental)

### Goal per role
- About 3 recruiters or HR people who cover the role's function or location.
- Plus 1 hiring manager or team member when the evidence is clear.
- Everyone verified as **currently at the company**.

### Methods to compare
LinkedIn is **one source among many**, not the default. Run **every method that applies** on each role during Phase 3, and tag each candidate with the method(s) that found them. Methods are grouped by where the name comes from.

**A. The posting itself (free, highest precision)**

| ID | Method | How |
|---|---|---|
| A1 | **Posting clues** | Recruiter tags (`#LI-AB1` gives initials to match), named contacts, "questions? contact…", the req owner, team or department name. |
| A2 | **Reports-to line** | If the posting says "reports to the Director of Data Engineering", search for who holds that title at the company. That person is usually the hiring manager. |
| A3 | **Reposts of the posting** | Search a distinctive sentence from the posting in quotes. Reposts on job boards, university boards or newsletters sometimes name the poster or recruiter. |

**B. The company's own pages (free)**

| ID | Method | How |
|---|---|---|
| B1 | **Careers and recruiting pages** | "Meet our recruiters", "Talent team", university recruiting and career-fair pages often name campus and technical recruiters. |
| B2 | **Team and leadership pages** | About, leadership, "our team", department pages. Universities, hospitals and government agencies often have full staff directories with emails. |
| B3 | **Company blog bylines** | Engineering, data or product blog authors. A post about the team's stack often names the manager. |
| B4 | **Press releases and newsroom** | New hires, promotions, reorganizations, team launches. |

**C. The public web beyond the company (free)**

| ID | Method | How |
|---|---|---|
| C1 | **Conference and meetup speakers** | Speaker pages, agendas, recorded talks, podcasts. Good for team leads and managers in the role's area. |
| C2 | **Papers and patents** | Google Scholar, arXiv, PubMed, Google Patents. Authors and inventors at the company reveal research and ML teams (and corresponding-author emails). |
| C3 | **GitHub** | The company's GitHub org members, maintainers of its open-source repos, commit authors. Tech roles only. |
| C4 | **Other social platforms** | Public "we're hiring" posts on X, Bluesky, Mastodon, Threads, Reddit; personal sites and blogs. |
| C5 | **News and trade press** | Interviews and quotes that name managers in the department. |
| C6 | **LinkedIn via web search** | Searches like `site:linkedin.com/in "<Company>" ("talent acquisition" OR recruiter) "<region>"`. Read search snippets only. **Never log in to or scrape LinkedIn.** |

**D. People-data APIs (free tiers or paid, need my API key)**

| ID | Method | How |
|---|---|---|
| D1 | **Hunter Domain Search** | `GET https://api.hunter.io/v2/domain-search?domain=<company.com>&department=hr` returns people at the domain with names, positions and **emails with sources** in one call. Test it as a combined people + email method. Try the `it`, `executive` and other departments for managers. |
| D2 | **Apollo People API Search** | `POST https://api.apollo.io/api/v1/mixed_people/api_search` with `person_titles[]`, `q_organization_domains_list[]`, `person_locations[]`. The docs say search costs **0 credits** (needs a master API key); results have limited fields and no emails. Use it to find names and titles, then get emails through section 5. Check what my plan allows first. |
| D3 | **People Data Labs / Coresignal** (only if I approve paying) | Large-scale people search by company, title and location. Test only if D1 and D2 leave gaps. |

**E. People I know and networks (free)**

| ID | Method | How |
|---|---|---|
| E1 | **Alumni** | My university's alumni directory and career-services employer contacts. Alumni at the company are worth adding to the "could also reach out to" list even when they aren't recruiters. |
| E2 | **Startup profiles** | For startups: Wellfound and Crunchbase list founders and early team. At a small company the founder or head of the function often does the hiring. |
| E3 | **Pasted list** | Contacts I paste from Codex or elsewhere. |

### Rules for every method
- Use only public pages and APIs I have keys for. Never log in to a site as me to scrape it, and respect each site's terms.
- A name from any one source is a **lead, not proof**. Confirm the person is current with a second source (section "Verify" below) before picking them.
- Try at least two **query variants** in the search-based methods (e.g. "recruiter" vs "talent acquisition partner" vs "technical recruiter" vs "university recruiter"; city vs state vs "remote"), and record which variant found each person.
- Cost order: run A, B and E1/E3 first, then C, then D. Spend paid credits only on roles where the free methods leave gaps, except during Phase 3 when D1 and D2 are tested on every role to measure them.

### Verify each person is current
Use dated snippets (last ~6 months), company pages, or the company/title an email lookup returns. Drop anyone who has moved on. Mark confidence: `high` (clear current evidence), `medium`, `low`.

**Codex-named people:** if `find_email.py` returns `employment_confirmed: true` (Apollo title at the company, a format-built address verified valid, or Hunter sources on the company's own site), that is the second source: no extra web searches. Web-search only for slots Codex didn't fill (usually the hiring manager).

### Record everything in `data/experiments.csv`
One row per candidate per role, written by **`scripts/log_contacts.py <role folder> [--minutes N]`** after `make_draft.py` (and again after scheduling, so send times are picked up). It reads the role folder (`role.json`, `codex_contacts.json` for every candidate Codex named, `email_plan.json`, `drafts.json`) and the logs (`email_lookups.csv`, `contacts.csv`, `sent_log.csv`). Rerunning updates rows in place and never clears a filled value.

Columns: `date, company, role, req_id, role_url, ats, employer_type, track, candidate, title, contact_type, found_by, method, link_to_role, picked (Y/N), employment_confirmed, email_found (Y/N), email, email_source, verify_status, cost_credits, minutes_spent, draft_id, status, scheduled_for, sent_at, replied, bounced, reply_quality, notes, logged_at`

- `found_by` is where the person first came from (`codex`, or the method code such as `B2`); `method` is the full chain (e.g. `codex+C6+apollo`).
- Fill outcome columns by hand: `log_contacts.py --set "Jane Doe" --company "Acme" replied=Y reply_quality=positive`.
- `log_contacts.py --summary` totals candidates, picks, emails, sends, replies and credits by method, source, employer type and contact type.
- Reply data will be filled in by `reply_tracker.py` once it exists.

### How to score methods
For each method, report:
- **Hit rate:** share of roles where it found at least one usable person
- **Precision:** share of its candidates that were current and relevant
- **Unique finds:** good people only this method found
- **Email rate:** share of its picks where we got a valid email
- **Cost:** credits and time per usable contact
- **Reply rate** (Phase 4 onward): the number that matters most

At the end of Phase 3, propose a default pipeline as an **ordered list with stop rules**, for example: "A1 + A2, then B1, then D1, then C6; stop once 3 recruiters + 1 manager are verified." Also note which methods work best for which kind of employer (big tech, startup, university, hospital, government), since that will likely differ. I approve or change it.

### Rules that never change
- Never invent names, titles, emails or hiring responsibilities.
- Never write "I saw your post about…" unless that person posted about this specific role.
- People not picked go in a names-only "you could also reach out to" list in the report.

---

## 5. Finding work emails

**Decided 2026-12-19, after a 10-job free-only trial** (people found for 8 of 10 roles, published emails for 9 of 19 people, almost all at universities, hospital labs and startups; details in `data/research/`). People are found with free sources only (section 4). Email APIs are used **only for people already picked and verified, when free sources found no email.**

1. **Free sources first:** the person's own published address (lab, faculty and team rosters, staff directories, paper corresponding-author emails via PubMed, GitHub READMEs, conference pages), then company-published aliases that fit outreach (e.g. founders@; not support, accommodations or bot inboxes).
2. **Email format, if known:** if 2+ published addresses at the domain show the format, build the address and **verify it** (step 4). It goes in To only if it verifies as valid, or with my explicit OK, and it's marked `format-guess` in the report.
3. **Email APIs, in this order, until one returns an address** (provider comparison: `docs/people-and-email-sources.md`):
   - **Run it with `scripts/find_email.py`**, one picked person at a time: it applies steps 1–5 in order, logs to `data/email_lookups.csv`, and returns `next_step: linkedin_outreach` when nothing passes. The pieces: `hunter_lookup.py find|verify`, `apollo_reveal.py`, `zerobounce_verify.py`, `millionverifier_verify.py`.
   - **Hunter Email Finder:** universities, hospitals, pharma, research orgs (it indexes public pages and shows its sources).
   - **Apollo / GetProspect:** companies (free monthly quotas).
   - **FullEnrich (paid, only when the free quotas are used up or returned nothing):** best coverage; it only charges when it finds a verified email.
   - **Wiza:** last resort only, run by hand (not part of `find_email.py`), when a LinkedIn URL from search results is the only identifier.
4. **Verify** every address that didn't come back from its tool as `valid`. `find_email.py` tries, in order, each while it has credits: **ZeroBounce** (free monthly credits), **MillionVerifier** (100 free one-off credits, then cheap pay-as-you-go; `millionverifier-api-key`), then **Hunter verify** (0.5 credit). A verifier with no key stored or no credits is skipped.
   - **Default since 2026-12-20: `lookup_mode: "free_first"`.** Free stage first: published emails, then **public GitHub commits** (`github_emails.py`, run automatically: an address at the company's domain committed under the person's name), then a format guess checked by ZeroBounce only. None of these spend a credit except the ZeroBounce check. **Only if the free stage finds no email**, fall back to the API keys: a guess ZeroBounce couldn't check goes to the next verifier, then Hunter/Apollo with the full verify chain. GitHub commits can be years old, so current employment still needs its own check (e.g. the company's blog or team page).
   - **`lookup_mode: "zerobounce_only"`** in `config.json` (or `find_email.py --mode zerobounce_only`): no Hunter, Apollo, MillionVerifier or Wiza calls at all. Only published emails and format guesses are used; ZeroBounce checks format guesses only (published emails aren't checked, to save credits). When ZeroBounce is out of credits, a guess comes back as `format_guess_needs_user_ok` and goes in To only with my OK. Switch back with `"lookup_mode": "full"`.
5. **Accept only when** it's a **work** email, status `valid`, and the matched name and company agree with the person. If the domain accepts any address (catch-all), accept it only if two independent sources give the same address. Otherwise leave To empty and put the person on the "reach out on LinkedIn" list.
6. If a lookup finds nothing, retry **once** with a different input (name + domain, or the LinkedIn URL from search results).
7. **Never put an unverified guess in To without my OK.** Mark every guess as unverified in the report.

### Wiza script (`scripts/wiza_lookup.py`)
- API key in `keyring` under service `wiza-api-key`. Set it once with `python -c "import keyring,getpass; keyring.set_password('wiza-api-key','default',getpass.getpass())"`.
- API base `https://wiza.co/api`, header `Authorization: Bearer <key>`:
  - `POST /individual_reveals` with `{"individual_reveal": {"profile_url": "<url>"}, "enrichment_level": "partial", "email_options": {"accept_work": true, "accept_personal": false}}`. Without a URL use `full_name` + `domain` or `company`.
  - `GET /individual_reveals/{id}`: poll every ~3 s up to ~2 min.
  - `GET /meta/credits`: balance.
- Guardrails built into the code:
  - Partial enrichment only. Never request phones or personal emails. Discard other fields.
  - Log every attempt to `data/wiza_ledger.csv` **before** calling.
  - **Cache:** same URL, or same name at same company, returns the saved result.
  - **Cap:** 3 lookups per company per date unless `--user-approved-over-cap`.
  - Flags: `--company --date --name [--linkedin] [--domain] --credits --dry-run`. Prints JSON.

---

## 6. Email drafts in Gmail

### 6.1 Gmail API access (one-time, Phase 0)
1. In Google Cloud Console: create a project, enable the **Gmail API**, set up the OAuth consent screen as **External / Testing** with my Gmail as a test user, and create an **OAuth client ID of type Desktop app**. Download it as `credentials.json`.
2. Scope: `https://www.googleapis.com/auth/gmail.compose` (create drafts) plus `gmail.modify` (labels) and `gmail.readonly` (reply tracking). No send scope is needed on the Python side, since sending happens in Apps Script.
3. Use `google-auth-oauthlib` for the first login in the browser; the token is saved to `%USERPROFILE%\.cold-email\token.json`, outside the repo.
4. Note: tokens for apps in "Testing" mode expire after 7 days. If a call fails with `invalid_grant`, re-run the login. (Publishing the app removes this, but isn't needed.)

### 6.2 `scripts/make_draft.py`
- Builds a MIME message (plain text body, resume PDF attached, file name `<FirstName>_<LastName>_Resume.pdf`), runs the validator, then calls `users.drafts.create`.
- Applies Gmail label `outreach/<Company>` so drafts are easy to find.
- Records `draft_id, message_id, thread_id, to, company, role` in `data/contacts.csv`.
- Creates drafts **one at a time** and stops at the first failure.

### 6.3 Format
- **Subject:** exactly `<Exact role title> role at <Company>`.
- **Body:**
  ```
  Hi <First name>,

  Hope you are doing well! I saw the <exact role> opening at <Company> and wanted to reach out because it aligns with my experience and what I'm looking for next.

  <ONE paragraph: experience opener -> 2–3 concrete things relevant to THIS role -> optional project/cloud line -> light closer or none>

  I've attached my resume for you to look at. Would you be open to a quick chat about the opportunity? Thanks for your time. Have a great day!

  Best,
  <First name>
  <email>
  ```
- **Length:** about 100 to 190 words before the signature.
- **Manager or team member version:** add one short line tied to their team's real work, and ask "Would you be open to a quick chat about your team and the role?"

### 6.4 Writing rules
- Use only facts from the resume PDF being attached. Never invent results, tools or responsibilities.
- Pick 2 or 3 experiences that matter most for this posting. Don't summarize the whole resume.
- Plain, specific words. Name each tool once. Mention clouds only when the posting names them.
- No numbers or percentages in emails. Past tense for past work. Blend roles together.
- No em or en dashes. No filler ("leverage", "passionate", "uniquely positioned", "I'd welcome the opportunity").
- Keep closers simple ("so this role feels like a natural next step").
- Relocation line only for on-site or hybrid roles.
- Research the company and contact first; connect only to work they really do.

### 6.5 Validator (`scripts/validate_draft.py`)
Reject a draft if any fail: no en/em dashes, greeting present, fixed opening and ask lines present, signature present, subject format, word count in range, attachment exists, To is a valid address or explicitly empty.

---

## 7. Scheduling with Gmail

Gmail's API has no schedule-send, so scheduling runs in **Google Apps Script**, inside my own Google account. It works even when my laptop is off.

### How it works
1. When I say "schedule for <time>", Claude runs `scripts/schedule_drafts.py --at "YYYY-MM-DD HH:MM" --company "<X>" [--stagger N]`, which adds a Gmail label to each draft's thread: `sched/YYYY-MM-DD_HHMM` (in my time zone from section 0). `--list`, `--cancel` and `--verify` handle the rest.
2. An Apps Script with a **time-driven trigger every 5 minutes** looks at drafts carrying a `sched/...` label. When the time has passed, it sends the draft (`GmailApp.getDrafts()`, then `draft.send()`), removes the label, adds `outreach/sent`, and logs a row to a Google Sheet.
3. Claude then checks the Sent folder through the Gmail API and copies the results to `data/sent_log.csv`.

### Claude: write `apps_script/scheduler.gs` with these guardrails
- Sends **only** drafts that carry a `sched/...` label. Never touches anything else.
- **Kill switch:** if script property `PAUSED` is `true`, do nothing.
- **Daily cap:** at most `<N, e.g. 40>` sends per day; stop and log if reached.
- **Test mode:** if script property `ALLOWED_TO` is set, send only to those addresses (used in Phase 2, removed afterwards).
- **Stale guard:** if a draft is more than 2 hours late (e.g. the trigger was down), don't send it. Log it as `missed` so I can reschedule.
- Logs every action (sent, skipped, missed, error) to the Sheet.
- Set the script project's time zone to match section 0.

### Setup steps (Phase 2, I do the clicks, Claude gives exact instructions)
1. Go to script.google.com, create a project, paste `scheduler.gs`.
2. Set the time zone and the `PAUSED=false` property.
3. Add a time-driven trigger: `checkScheduled`, every 5 minutes.
4. Authorize it with my Gmail account.

### Changing or cancelling
- **Cancel:** remove the `sched/...` label (draft stays unsent).
- **Reschedule:** swap the label for a new time.
- **Fix the text:** create the corrected draft, move the label to it, delete the old draft.
- **Stop everything:** set `PAUSED=true`.

### Fallback
If Apps Script doesn't work for some reason, Claude saves the drafts and gives me a list of send times; I use Gmail's own "Schedule send" button. Don't automate the Gmail web UI.

---

## 8. Reply tracking (`scripts/reply_tracker.py`)

- For each sent thread in `data/sent_log.csv`, check through the Gmail API whether anyone other than me replied, and whether it bounced.
- Write `replied (Y/N)`, `bounced (Y/N)` and days-to-reply back to `data/experiments.csv`.
- Report reply rate by method, by contact type (recruiter vs manager) and by send time.
- Bounced emails count against the email source that produced them.

---

## 9. Report for each batch

- Roles processed, skipped (and why), flagged
- For each role: resume track used, picked contacts (with method and confidence), "you could also reach out to" names
- Emails: free source, Wiza, or guess; drafts with empty To
- Wiza credits used
- Drafts created, and scheduled send times once I say "schedule"

---

## 10. Daily loop (summary)

1. I send a job link with its track. You run `fetch_posting.py URL --track T` and tell me the flags and the email domain.
2. I paste Codex's people table; you run `parse_codex.py --role-folder <folder>`, then check people (web search only for slots Codex missed).
3. For each pick, `find_email.py` (stop searching once `employment_confirmed` is true). You write `email_plan.json`, run `build_drafts.py <folder>`, then `make_draft.py <folder>\drafts.json`, then `log_contacts.py <folder> --minutes N`.
4. You report. I review the drafts in Gmail.
5. I say "schedule for <time>"; you run `schedule_drafts.py` to label the drafts and confirm the times.
6. After sending, you confirm against Sent and rerun `log_contacts.py <folder>` to record send times. Weekly, you run reply tracking, record replies, and report `log_contacts.py --summary`.
7. Corrections become memory.
