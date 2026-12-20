# Your setup steps (Phases 0 to 2)

Run commands from `C:\Job Search\Cold Emailing` in a VS Code terminal.

## Phase 0

### 1. Fill in `config.json`
Your first and last name, your Gmail address, time zone, and the resume track names and file paths. Then put your resume PDFs in `resumes\` with the names you used (for example `resumes\DE.pdf`).

### 2. Gmail API access (about 10 minutes, once)
1. Go to https://console.cloud.google.com/ and sign in with the Gmail account you'll send from.
2. Top bar: **Select a project > New project**. Name it `cold-email`. Create it and select it.
3. **APIs & Services > Library**: search "Gmail API" and click **Enable**.
4. **APIs & Services > OAuth consent screen** (may be called **Google Auth Platform**):
   - App name `cold-email`, your email as support and developer contact.
   - Audience / user type: **External**. Leave it in **Testing**.
   - **Test users**: add your own Gmail address.
5. **Clients** (or **Credentials > Create credentials > OAuth client ID**): application type **Desktop app**, name `cold-email-cli`. Create it, then **Download JSON**.
6. Save that file as `C:\Users\<you>\.cold-email\credentials.json` (create the `.cold-email` folder). It stays outside the git repo.
7. Run:
   ```
   .venv\Scripts\python.exe scripts\gmail_check.py
   ```
   A browser opens. Pick your account. Google will warn "Google hasn't verified this app": click **Continue** (it's your own app). Allow the permissions.
   **Exit check:** it prints your Gmail address, `matches_config: true` and your draft count.

Note: in Testing mode the login expires every 7 days. The scripts open the browser again when that happens.

### 3. API keys (optional, any time)
Create free accounts, copy each API key, and store it. The key is typed at a hidden prompt and never shown:
```
.venv\Scripts\python.exe scripts\set_key.py hunter
.venv\Scripts\python.exe scripts\set_key.py apollo
.venv\Scripts\python.exe scripts\set_key.py wiza
```
- Hunter: https://hunter.io > API (in account settings).
- Apollo: Settings > Integrations > API. People search needs a **master** key; check whether your plan offers one.
- Wiza: account API settings.

Check what's stored with `set_key.py hunter --check`, then `hunter_lookup.py account` to see remaining quota.

## Phase 1: test draft
```
.venv\Scripts\python.exe scripts\make_draft.py --test-to-self
```
In Gmail (web and phone), open **Drafts** and check: plain font, blank lines between paragraphs, subject `Test Data Engineer role at Example Co`, resume attached as `First_Last_Resume.pdf`, label `outreach/Example Co`. Don't send it by hand; Phase 2 uses it.

## Phase 2: scheduler
1. Go to https://script.google.com > **New project**. Name it `cold-email-scheduler`.
2. Delete the sample code and paste all of `apps_script\scheduler.gs`. Save.
3. **Project Settings** (gear icon):
   - **Time zone**: the same one as in `config.json`.
   - **Script properties**: add `ALLOWED_TO` = your own Gmail address (test mode: it will only send to you), and `DAILY_CAP` = `40` (or your number).
4. Back in the editor, choose the `setup` function and click **Run**. Authorize it (same "unverified app" warning: **Advanced > Go to cold-email-scheduler**). The log shows a link to the new **Cold email scheduler log** sheet.
5. **Triggers** (clock icon) > **Add trigger**: function `checkScheduled`, event source **Time-driven**, type **Minutes timer**, **Every 5 minutes**. Save.
6. Tell Claude "Phase 2 test". Claude will create a second test draft, schedule both 10 minutes apart, and cancel one so you can watch it.
7. After the test passes, delete the `ALLOWED_TO` property so real outreach can go out.

Kill switch at any time: add the script property `PAUSED` = `true`.
