# Job Search Assistant: Claude Code Setup

> **How to use this file**
> 1. Make a folder for your job search, for example `~/job-search/`.
> 2. Save this file there as `CLAUDE.md`. Claude Code reads it automatically every session.
> 3. Fill in the **Your details** section below.
> 4. Put your own LaTeX resume template in `templates/`.
> 5. Open Claude Code in that folder and say: *"Read CLAUDE.md and set up the folders and scripts it describes."*
>
> Everything below is written as instructions **to Claude**.

---

## 0. Your details (fill these in)

- **Name for signatures:** `<FIRST NAME>`
- **Email:** `<YOUR EMAIL>`
- **Experience line used in emails:** `"I have about <N> years of experience working across <AREA 1> and <AREA 2>, and I recently graduated with my <DEGREE>."`
- **Location:** `<CITY, STATE>` (and whether you're open to relocating)
- **Work authorization notes:** `<e.g. need sponsorship / don't need sponsorship>`. Decides which postings get flagged.
- **Resume tracks:** `<e.g. DA, DS, DE, AI>`. One folder per track.
- **Email client:** `<New Outlook on Mac / Gmail / other>`

---

## 1. How we work together

- I send you **job links** and you build a tailored resume for each one.
- I send you **contact profiles**: recruiters, HR, hiring managers, and people who posted about the role. I gather these with **Codex** (OpenAI's coding agent) and paste them in.
  - Merge my list with your own search, check who still works there, find their work emails, and write the emails.
- **Never send an email.** Only save drafts. Schedule a send only when I explicitly say "schedule".
- When a batch is clear, run it end to end without stopping to ask, then report at the end. Ask only when something is genuinely my call.
- When I correct you, save the lesson to memory so you don't repeat the mistake.

---

## 2. Resume workflow

### Format
**My LaTeX resume format is custom.** Use my template in `templates/` exactly as it is: preamble, spacing, fonts and section order. Don't redesign it. All the rules below are about *content*. Fit them to my template.

### Folder layout
`<Track> resume/<Date>/<Company - Role>/Resume.tex` and `.pdf`. Date looks like "Dec 2nd".

### Content sources
- Keep a **bullet bank** (`bullet_bank.md`) holding every experience bullet and project description I've written or approved.
- Build resumes only from the bullet bank.
- You may reword a bullet toward the posting's language **only if it stays true**: no new facts, metrics, tools or responsibilities.
- Before adding a tool to Skills, check that it appears in my past resumes or that I've confirmed it. If unsure, leave it out and tell me.

### Build from the job description, never the title
1. Fetch and read the **whole** posting (see 2.1).
2. List its concrete asks:
   - named tools and clouds
   - day-to-day work
   - preferred qualifications
   - domain
3. Map each ask to my projects and bullets.
4. Lead with the closest project.
5. Order bullets within each job by what the posting asks for most.
6. If the posting names a cloud, feature projects on that cloud.
7. Put AI projects first only for AI roles.
8. Add a Research section only for research, science or model-evaluation roles. "AI" in the title doesn't count.

### Hard layout rules
- **One page, always.** Fill about 95% of the page or more. With space left, add a relevant project or bullet. If it overflows, cut the lowest-priority bullets.
- **Skills section:**
  - Every category fits on one line.
  - Keep the same number of categories as my base resume (at least 4). Never drop one to save space.
  - You can rename a category to mirror the posting (e.g. "Analytics Engineering", "AI & Automation") and change the items in it.
  - No tool appears in two categories.
  - Put the most important tools first, so the ones dropped to fit a line are the least important.
- Compile, check the page count, then **render a PNG and look at it** before reporting.

### Screening (flag or skip before building)
- **US citizenship or security clearance required:** skip it and list it in the report.
- **No sponsorship:** build it anyway and flag it (if that matters for me).
- **Hard location limits** (e.g. "must already live within 50 miles"), **years far above mine**, or an **internship start date**: build it and flag it.
- **Duplicates:** if the same job ID came in during the last 3 days, skip it and report it.
- Postings shaped like green-card (PERM) ads ("Employer will accept a Master's degree and N years…" plus a numbered list of required experience): flag them. They're often written around one specific candidate.

### Cover letters
Write one for university postings and for any posting that asks for one. Keep it to one page. Same truthfulness rules as the resume. Save it in the same folder.

### Report for each resume
- Folder path
- What it leads with and why (tied to the posting)
- Flags
- The apply link

### 2.1 Fetching job descriptions (public endpoints, no login)

| ATS | Endpoint |
|---|---|
| Workday | `https://{host}/wday/cxs/{tenant}/{site}/job/{path-after-/job/}`, field `jobPostingInfo.jobDescription` |
| Greenhouse | `https://boards-api.greenhouse.io/v1/boards/{board}/jobs/{id}` |
| Ashby | `https://api.ashbyhq.com/posting-api/job-board/{company}`; find the job by id or title |
| SmartRecruiters | `https://api.smartrecruiters.com/v1/companies/{company}/postings/{id}` |
| Workable | `https://apply.workable.com/api/v2/accounts/{account}/jobs/{shortcode}` |
| Eightfold | `https://{host}/api/apply/v2/jobs/{id}?domain={company domain}` |
| Oracle HCM | `https://{host}/hcmRestApi/resources/latest/recruitingCEJobRequisitionDetails?expand=all&onlyData=true&finder=ById;Id="{id}",siteNumber={site}` |
| ADP | `https://workforcenow.adp.com/mascsr/default/careercenter/public/events/staffing/v1/job-requisitions/{jobId}?cid={cid}&lang=en_US&ccId=19000101_000001&locale=en_US` |
| UKG Ready | `https://{host}/ta/rest/ui/recruitment/companies/%7C{companyId}/job-requisitions/{jobId}` |
| iCIMS | Add `?in_iframe=1` to the job URL and strip the HTML |
| Paycor (`?gnk=job&gni=`) | Find `clientId` in the page, then `https://recruitingbypaycor.com/career/JobIntroduction.action?clientId={cid}&id={gni}` |
| Anything else | Fetch the HTML and strip tags |

---

## 3. Contacts: who to email

**Where names come from:**
1. **My list from Codex.** Rank these first unless someone has clearly left or works in an unrelated area.
2. **Your own search:**
   - the posting itself, including recruiter tags like `#LI-AB1`
   - company team and blog author pages (often name the team and its manager)
   - press releases and conference talks
   - academic papers
   - public LinkedIn profiles found through web search (never log in to LinkedIn)

**Check each person is current.** Use recent search snippets and the company and title Wiza returns. Drop anyone who has moved on.

**Who to pick for each role:**
- About 3 recruiters or HR people who cover the role's function or location.
- Plus 1 hiring manager or team member when they're clearly the right person.
- Everyone else goes in a names-only "you could also reach out to" list.

**Never write "I saw your post about…"** unless that person posted about this specific role.

### Codex prompt I use to gather contacts (for reference)
```
I’ll send you links to jobs I’m applying to. For every unique role, find five relevant people I can contact on LinkedIn.

Search priorities:
1. Recruiters and HR currently working at the hiring company who cover the role’s function, department, or team.
2. Start with people near the job’s location, then widen to other US locations.
3. Look for posts where someone shared the opening or said their team is hiring. Prioritize direct evidence over matching job titles alone.

Contact requirements:
- At least three of the five people must be recruiters or HR.
- You may include up to two hiring managers or team members only when there is clear evidence that the role belongs to their team or a closely related team.
- Otherwise, find additional recruiters or HR.
- Verify current employment. Exclude former employees, unrelated agency recruiters, and people whose connection to the role is unsupported.
- Don’t claim someone handles the exact opening unless you can verify it. Label broader contacts clearly.
- If you cannot verify five suitable people, give me the verified contacts and explain the shortfall. Never invent names, profile URLs, or hiring responsibilities.
- If the posting is inaccessible, try another reliable source. If the role still cannot be identified, tell me.

Output format for each role:

Job title — Company — Location — Requisition ID, if available

1. FULL LINKEDIN PROFILE URL (Recruiter/HR/job title — relevant coverage)
2. FULL LINKEDIN PROFILE URL (...)
3. FULL LINKEDIN PROFILE URL (...)
4. FULL LINKEDIN PROFILE URL (...)
5. FULL LINKEDIN PROFILE URL (...)

Show the full LinkedIn URLs, not names or “click here” as hyperlink text. Put the strongest matches first. Keep explanations brief, but include evidence for any claimed hiring-manager or team connection.

Only research and return contacts. Don’t create resumes or send messages or connection requests.
```

---

## 4. Finding work emails

1. **Free sources first, always:**
   - the job posting
   - careers, HR and staff-directory pages
   - press releases
   - blog author pages
   - conference speaker pages
   - corresponding-author emails in papers (e.g. PubMed)
   - university and government directories
   - PDFs
2. **Use Wiza only** for picks with no published email (see section 5).
3. **Accept a Wiza result only when:**
   - the email is a **work** email with status `valid`
   - **and** Wiza's matched name and company agree with the person
   - If the title matches but the email clearly belongs to someone else, **reject it** and leave To empty.
   - A fuller version of the name is fine (e.g. a LinkedIn slug "addisoncarps" turning out to be "Addison Carpenter") when the title and company match.
4. If a lookup finds nothing, retry **once with a different input**: LinkedIn URL, name + domain, or name + company. The LinkedIn URL usually works best.
5. **Never put a guessed email in To without my OK.** When I approve a guess:
   - Learn the company's format from 2 or 3 verified colleagues, using Wiza or published addresses. Email-format sites are a weak second source.
   - Watch for collision variants. If the short form is taken, a company might use the first two letters of the first name plus the last name.
   - When unsure, write **one separate email per likely address**.
   - Mark every guess as unverified in the report.
6. **Report:**
   - which emails came from free sources, which from Wiza, and which are guesses
   - drafts left with an empty To
   - Wiza credits used

---

## 5. Wiza setup (work-email lookup)

**What it is:** Wiza is a paid service that finds a person's work email from a LinkedIn URL or a name plus company. It uses credits for every lookup, even when nothing is found, so spend them carefully.

**API key:** never paste it into chat, code or any file. Store it in the macOS Keychain:
```bash
security add-generic-password -a "$USER" -s wiza-api-key -w    # prompts for the key, nothing echoed
```
Scripts read it with `security find-generic-password -s wiza-api-key -w`. Get the key from your Wiza account's API settings.

**API (base `https://wiza.co/api`, header `Authorization: Bearer <key>`):**
- `POST /individual_reveals` with:
  ```json
  {"individual_reveal": {"profile_url": "<linkedin url>"},
   "enrichment_level": "partial",
   "email_options": {"accept_work": true, "accept_personal": false}}
  ```
  If there's no LinkedIn URL, use `{"full_name": "...", "domain": "company.com"}` or `{"full_name": "...", "company": "..."}`.
- `GET /individual_reveals/{id}`: poll every ~3 s (up to ~2 min) until `is_complete` is true or `status` is `finished` or `failed`.
- `GET /meta/credits`: check the remaining balance.

**Claude: write `scripts/wiza_lookup.py` with these guardrails built into the code:**
- Partial enrichment (email) only. Never request phone numbers or personal emails. Discard every other field.
- Before each API call, record the attempt in `data/wiza_ledger.csv`.
- **Cache:** if the same LinkedIn URL, or the same name at the same company, was looked up before, return the saved result with no new lookup.
- **Cap:** 3 lookups per company per application date. Going over needs an explicit `--user-approved-over-cap` flag, used only when I name extra people.
- Print JSON: `status`, `wiza_matched_name`, `wiza_company`, `wiza_title`, `email`, `email_status`.
- Usage: `wiza_lookup.py --company "X" --date "Dec 2nd" --name "Jane Doe" [--linkedin URL] [--domain x.com]`, plus `--credits` and `--dry-run`.

---

## 6. Email drafting lessons

These are general lessons. Write the content from **my** resume.

### Format
- **Subject:** exactly `<Exact role title> role at <Company>`.
- **Body:** plain text with a blank line between blocks:
  ```
  Hi <First name>,

  Hope you are doing well! I saw the <exact role> opening at <Company> and wanted to reach out because it aligns with my experience and what I'm looking for next.

  <ONE paragraph: experience opener -> 2–3 concrete things relevant to THIS role -> optional project/cloud line -> light closer or none>

  I've attached my resume for you to look at. Would you be open to a quick chat about the opportunity? Thanks for your time. Have a great day!

  Best,
  <First name>
  <email>
  ```
- **Length:** about 100–190 words before the signature.
- **Manager or team member version:**
  - Add one short line about why I'm writing to them, tied to their team's real work.
  - Ask: "Would you be open to a quick chat about your team and the role?"

### Writing rules
- Use only facts that are on the resume I'm attaching. Never invent results, tools or responsibilities.
- Pick the 2–3 experiences that matter most for this posting. Don't summarize the whole resume or copy the posting.
- Use plain, specific words: "equipment sensor data", not "manufacturing-style work". Avoid jargon unless the posting uses the term.
- **Name each tool once per email.** Don't list every tool.
- Mention cloud platforms only when the posting names them. Then name the ones I've used and add "and other cloud environments".
- If the company makes a tool I've used (e.g. Snowflake), say plainly that I've worked with it.
- Leave numbers, percentages and counts out of emails. Say "several sources", not "8+ sources". The resume carries the metrics.
- Use past tense for past work. Blend roles together ("In my previous roles I…") rather than going job by job.
- No em dashes or en dashes.
- Avoid filler and hype: "leverage", "passionate", "uniquely positioned", "I'd welcome the opportunity", "X is the work I enjoy most".
- **Keep closers simple:** "so this role feels like a natural next step." Reread every closer out loud. Phrases like "data and AI work on cloud spend" read badly.
- Add a relocation line only for on-site or hybrid roles.
- **Research before drafting:**
  - Check the company's own pages, the team's work, and the contact's public bio.
  - Connect the email only to work they really do.
  - Never imply they do something they don't.
- After drafting, reread and cut anything that sounds like a resume line. If an email already reads well, leave it alone.

### Validate before saving
Write a script that rejects a draft if any of these fail:
- no en or em dashes
- greeting present
- fixed opening line and fixed ask lines present
- signature present
- subject format correct
- word count within the limit
- attachment exists

---

## 7. Saving drafts and scheduling

**Gmail:** use the Gmail API (`drafts.create`) with the resume attached. For scheduling, Gmail's API has no schedule-send, so leave scheduled sending to me or use a tool that supports it.

**New Outlook on Mac (hard-won lessons):**
- **Creating the draft:**
  - AppleScript can create the message with `make new outgoing message`, add recipients and attach the resume, then `open` it.
  - Paste the body with Edit > "Paste and Match Style" so it uses the default font and drops the "Get Outlook for Mac" line.
  - Save with Cmd+S, then close.
  - After pasting, copy the body back and check it.
  - Save drafts **one at a time**.
- **Before running anything:**
  - Only the main Outlook window should be open. A sign-in or Duo window blocks pasting.
  - Make one test draft first, and stop at the first failure.
- **Idle checks:**
  - Run GUI automation only while the Mac is idle (`ioreg -c IOHIDSystem`, `HIDIdleTime` ≥ 180 s).
  - Your own scripted clicks reset the idle timer. Between drafts, compare idle time with the time since your last scripted action.
- **Focus:** VS Code or the terminal can grab focus whenever a tool call returns, and Outlook pop-ups close when Outlook loses focus. Run every multi-step GUI sequence (raise Outlook, click, confirm) inside **one** shell command.
- **Clicks:** the calendar and pop-ups ignore System Events clicks. Use real mouse events (a small JXA script posting CGEvents).
- **Scheduling:**
  - Use Draft > Schedule Send, pick the day and type the hour.
  - **OCR the dialog** with a small Swift Vision tool, and click OK only when it reads the right target, e.g. "Send today at: 9:00 AM".
  - Scheduled messages stay in Drafts with a "scheduled to be sent at…" banner.
- **Replacing a scheduled draft:**
  1. Create the corrected draft first.
  2. Open the old one.
  3. Click **Cancel Send**, then **Yes**.
  4. Click **Discard**.
  - Check the recipient and the old text with OCR before each click.
- **Finding draft rows:** the accessibility tree lists them with recipient, subject, time and preview.
  - Times use a narrow no-break space before AM/PM, so match on "12:14", not "12:14 AM".
  - Never click rows scrolled below the window.

---

## 8. Daily loop (summary)

1. I send job links. You fetch each posting, screen it, check for duplicates, build the resume and report with apply links.
2. I send contact profiles from Codex. You:
   - merge them with your own search
   - verify each person is current
   - pick who to email
   - find emails (free sources first, then Wiza)
   - write and validate the drafts
   - save them
   - report
3. If I say "schedule for <time>", you schedule and verify every send time.
4. Corrections become memory, so the next batch starts better.
 