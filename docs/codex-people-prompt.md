# Codex prompt: find the right people for each job

Paste everything inside the box into Codex, then add the job links at the bottom.

```
I'm applying to the jobs listed at the bottom. For each job, find the specific people I should contact about THAT opening, so I can email them. Only research and return people: don't find emails, don't message anyone, don't send connection requests.

## Who to find (in priority order)
1. **Hiring manager**: the person the role reports to, or who leads the team the role sits on. Use the posting's team name, "reports to" line, product area and location to identify the team, then find who leads it (usually one level above the role: e.g. for an ML Engineer, the ML Engineering Manager / Head of ML / Director for that team).
2. **Team members**: 1–2 senior engineers or scientists on that same team.
3. **Recruiters**: technical or university recruiters at the company who cover this function (ML/AI/data/engineering) and this location or region. Prefer anyone who posted or shared this opening.
4. **Startups under ~50 people**: the founder closest to the work (usually the CTO) and the head of ML/engineering, instead of recruiters.
5. **Agency postings**: the agency recruiter who posted it.

Target per job: 1–2 hiring managers or team leads, 1–2 team members, and 1–2 recruiters (5 people). Strongest matches first.

## Evidence rules (strict)
- Only people who **currently** work at the hiring company. Check their current title and company; exclude anyone who has left, and anyone at a different company with a similar name.
- Every person needs **evidence tying them to this role**: same team or org, same product area, posted about this opening, named in the posting, or a recruiter whose profile says they cover this function or location. A matching title alone is not enough for a hiring manager.
- Label each person's link to the role: **direct** (named in the posting, posted about this opening, or clearly leads this exact team), **team** (works on or leads the same team/org), or **broad** (right function at the company, team not confirmed).
- Never invent names, profile URLs, titles or responsibilities. If you can't verify enough people, return fewer and explain the shortfall.
- If the posting is closed or inaccessible, try another reliable copy (the company's careers site); if the role still can't be identified, say so.

## Output format (use exactly this for each job)

### <Job title> — <Company> — <Location> — <Req ID if shown>
Posting link: <url>
Team / reports to (as stated or inferred): <text>

| # | Full name | Current title | Contact type | Link to role | Evidence | Full LinkedIn URL | Other public profile (team page, GitHub, papers), if any |
|---|---|---|---|---|---|---|---|
| 1 | | | hiring_manager / team_member / recruiter / founder / agency_recruiter | direct / team / broad | one line: what shows they're current and tied to this role | https://www.linkedin.com/in/... | |

Shortfall (if fewer than 5): <why>

Rules for the table:
- Show the **full** LinkedIn URL as plain text, not a hyperlink label.
- One person per row; strongest match first.
- Keep evidence to one line each, and include a URL for it when it's not the LinkedIn profile itself.

## Jobs
<paste job links here, one per line>
```
