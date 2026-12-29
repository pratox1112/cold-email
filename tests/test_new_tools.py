"""fetch_posting, build_drafts and parse_codex with all HTTP mocked."""
import json
import sys
from datetime import date
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import build_drafts as bd  # noqa: E402
import common as C  # noqa: E402
import fetch_posting as fp  # noqa: E402
import parse_codex as pc  # noqa: E402

FIX = Path(__file__).resolve().parent / "fixtures"
TODAY = date(2026, 12, 20)
CFG = {"first_name": "Test", "last_name": "User", "gmail": "test.user@gmail.com",
       "resume_tracks": {"AI": "resumes/AI.pdf"}, "word_count_min": 100, "word_count_max": 190,
       "experience_line": "I recently finished my Master's in Computer Engineering at Example University",
       "relocation_line": "I'm based in Boston and happy to relocate to {city}"}


class Resp:
    def __init__(self, status, body):
        self.status_code, self._body = status, body
        self.text = body if isinstance(body, str) else json.dumps(body)

    def json(self):
        if isinstance(self._body, str):
            raise ValueError("not json")
        return self._body


@pytest.fixture
def web(monkeypatch, tmp_path):
    """Route requests.get by URL prefix; anything unrouted is a 404. Records every URL."""
    routes, seen = {}, []

    def get(url, **kw):
        seen.append(url)
        for prefix, body in routes.items():
            if url.startswith(prefix):
                return Resp(200, body)
        return Resp(404, "not found")
    import requests
    monkeypatch.setattr(requests, "get", get)
    monkeypatch.setattr(requests, "post", lambda *a, **k: (_ for _ in ()).throw(AssertionError("post")))
    monkeypatch.setattr(C, "DATA", tmp_path / "data")
    monkeypatch.setattr(C, "ROOT", tmp_path)
    return routes, seen


ASHBY_JOB = {
    "id": "abc-123", "title": "Applied AI Engineer", "department": "Engineering", "team": "AI",
    "location": "New York City", "isRemote": False, "workplaceType": "OnSite", "publishedAt": "2026-12-18T10:00:00Z",
    "jobUrl": "https://jobs.ashbyhq.com/Acme-Health/abc-123",
    "applyUrl": "https://jobs.ashbyhq.com/Acme-Health/abc-123/application",
    "descriptionHtml": "<p>Join us.</p>",
    "descriptionPlain": ("You have 2+ years of professional software engineering experience.\n"
                         "You're authorized to work in the United States.\n"
                         "You'll report to our Head of Engineering.\n"
                         "You're excited to work in-person in New York City, 5 days a week.\n"
                         "We are an equal opportunity employer regardless of citizenship."),
    "compensation": {"compensationTierSummary": "$150K – $220K"},
}
ASHBY_PAGE = ('<script type="application/ld+json">{"@type":"JobPosting","hiringOrganization":'
              '{"name":"Acme Health","sameAs":"https://www.joinacmehealth.com/"}}</script>'
              '<script>window.__appData = {"organization":{"name":"Acme Health",'
              '"publicWebsite":"https://www.joinacmehealth.com/"}};</script>')


def ashby_routes(routes):
    routes["https://api.ashbyhq.com/posting-api/job-board/Acme-Health"] = {"jobs": [ASHBY_JOB]}
    routes["https://jobs.ashbyhq.com/Acme-Health/abc-123"] = ASHBY_PAGE
    routes["https://joinacmehealth.com/"] = "<title>Acme Health | care</title>"
    routes["https://acmehealth.com/"] = "<title>Acme Health</title>"  # the lookalike: must never be chosen


def test_detect_ats():
    assert fp.detect("https://jobs.ashbyhq.com/B/f88")[0] == "ashby"
    assert fp.detect("https://boards.greenhouse.io/figma/jobs/62?gh_jid=62") == ("greenhouse",
                                                                                 {"board": "figma", "id": "62"})
    assert fp.detect("https://job-boards.greenhouse.io/acme/jobs/9")[1]["board"] == "acme"
    assert fp.detect("https://stripe.com/jobs/search?gh_jid=81")[1] == {"board": None, "id": "81"}
    assert fp.detect("https://jobs.lever.co/acme/1-2-3")[0] == "lever"
    wd = fp.detect("https://acme.wd5.myworkdayjobs.com/en-US/External/job/Boston-MA/ML-Engineer_R123")
    assert wd == ("workday", {"host": "acme.wd5.myworkdayjobs.com", "tenant": "acme", "site": "External",
                              "rest": "Boston-MA/ML-Engineer_R123"})
    assert fp.detect("https://jobs.smartrecruiters.com/Acme/744000-ml-engineer")[1] == {"company": "Acme",
                                                                                         "id": "744000"}
    assert fp.detect("https://acme.com/careers/ml")[0] == "html"


def test_ashby_fetch_domain_and_flags(web):
    routes, seen = web
    ashby_routes(routes)
    role = fp.build("https://jobs.ashbyhq.com/Acme-Health/abc-123", "AI", "Dec 20th", TODAY)["role"]
    assert role["company"] == "Acme Health" and role["title"] == "Applied AI Engineer"
    assert role["domain"] == "joinacmehealth.com" and role["domain_confidence"] == "high"
    assert not any("//acmehealth.com" in u for u in seen)  # the guess is never tried when the company links a site
    f = role["flags"]
    assert f["years_experience"][0]["min_years"] == 2
    assert f["work_authorization"]["no_sponsorship"] is False
    assert f["workplace"] == {"mode": "onsite", "days_per_week": 5,
                              "text": "You're excited to work in-person in New York City, 5 days a week."}
    assert "citizenship_or_clearance" not in f  # EEO boilerplate ignored
    assert role["age_days"] == 2 and role["compensation"] == "$150K – $220K"
    assert any("Head of Engineering" in p["who"] for p in role["people_named"])


def test_ashby_closed_when_not_on_board(web):
    routes, _ = web
    ashby_routes(routes)
    routes["https://api.ashbyhq.com/posting-api/job-board/Acme-Health"] = {"jobs": []}
    role = fp.build("https://jobs.ashbyhq.com/Acme-Health/abc-123", "AI", None, TODAY)["role"]
    assert "closed" in role["flags"]


def test_greenhouse_fetch_and_flags(web):
    routes, _ = web
    routes["https://boards-api.greenhouse.io/v1/boards/acme/jobs/9"] = {
        "title": "ML Engineer", "company_name": "Acme", "location": {"name": "Boston, MA"},
        "first_published": "2026-09-01T00:00:00Z", "absolute_url": "https://job-boards.greenhouse.io/acme/jobs/9",
        "requisition_id": "R-9", "departments": [{"name": "ML"}],
        "content": ("&lt;p&gt;PhD in Computer Science required.&lt;/p&gt;&lt;p&gt;Must be a U.S. citizen with an "
                    "active security clearance.&lt;/p&gt;&lt;p&gt;We will not sponsor visas.&lt;/p&gt;"
                    "&lt;p&gt;Degree from MIT, Stanford or a top-10 program.&lt;/p&gt;&lt;p&gt;Hybrid, 3 days a week "
                    "in office.&lt;/p&gt;&lt;a href=\"https://www.acme.ai/about\"&gt;About&lt;/a&gt;"),
    }
    routes["https://boards-api.greenhouse.io/v1/boards/acme"] = {"name": "Acme"}
    routes["https://acme.ai/"] = "<h1>Acme builds things</h1>"
    role = fp.build("https://job-boards.greenhouse.io/acme/jobs/9", "MLE", None, TODAY)["role"]
    f = role["flags"]
    assert role["domain"] == "acme.ai" and role["req_id"] == "R-9"
    assert f["phd"]["required"] is True
    assert f["citizenship_or_clearance"] and f["work_authorization"]["no_sponsorship"] is True
    assert f["degree_names_schools"]
    assert f["workplace"]["days_per_week"] == 3 and f["workplace"]["mode"] == "hybrid"
    assert f["stale_posting"]["age_days"] > 60


def test_greenhouse_404_is_closed(web):
    role = fp.build("https://job-boards.greenhouse.io/acme/jobs/404", "AI", None, TODAY)["role"]
    assert role["flags"]["closed"]


def test_lever_workday_smartrecruiters(web):
    routes, _ = web
    routes["https://api.lever.co/v0/postings/acme/l1"] = {
        "text": "Data Scientist", "categories": {"location": "Remote", "team": "Data"}, "workplaceType": "remote",
        "createdAt": 1766000000000, "hostedUrl": "https://jobs.lever.co/acme/l1", "applyUrl": "https://x/apply",
        "description": "<p>3+ years of experience.</p>", "lists": [], "additional": ""}
    assert fp.build("https://jobs.lever.co/acme/l1", "DS", None, TODAY)["role"]["flags"]["workplace"]["mode"] \
        == "remote"
    routes["https://acme.wd5.myworkdayjobs.com/wday/cxs/acme/Ext/job/Boston/MLE_R1"] = {
        "jobPostingInfo": {"title": "MLE", "jobDescription": "<p>Onsite.</p>", "location": "Boston",
                           "startDate": "2026-12-01", "jobReqId": "R1", "canApply": True},
        "hiringOrganization": {"name": "Acme Corp", "url": "https://www.acme.com"}}
    routes["https://acme.com/"] = "Acme Corp home"
    r = fp.build("https://acme.wd5.myworkdayjobs.com/en-US/Ext/job/Boston/MLE_R1", "MLE", None, TODAY)["role"]
    assert r["req_id"] == "R1" and r["domain"] == "acme.com" and r["company"] == "Acme"
    routes["https://api.smartrecruiters.com/v1/companies/Acme/postings/77"] = {
        "name": "FDE", "company": {"name": "Acme"}, "location": {"city": "Austin", "remote": False},
        "releasedDate": "2026-12-10T00:00:00Z", "refNumber": "REF7",
        "jobAd": {"sections": {"jobDescription": {"title": "Job", "text": "<p>Work on-site.</p>"}}}}
    r = fp.build("https://jobs.smartrecruiters.com/Acme/77-fde", "FDE", None, TODAY)["role"]
    assert r["req_id"] == "REF7" and r["location"] == "Austin"


def test_no_linked_site_never_guesses(web):
    routes, _ = web
    routes["https://careers.example.net/job/1"] = "<title>ML Engineer</title><main>Remote role.</main>"
    role = fp.build("https://careers.example.net/job/1", "AI", None, TODAY)["role"]
    assert role["domain_confidence"] in ("low", "none")


def test_duplicate_check_and_write(web, monkeypatch):
    routes, _ = web
    ashby_routes(routes)
    out = fp.main(["https://jobs.ashbyhq.com/Acme-Health/abc-123", "--track", "AI", "--date", "Dec 20th"])
    folder = C.ROOT / "roles" / "Dec 20th" / "Acme Health - Applied AI Engineer"
    assert out["summary"]["written"] and (folder / "posting.txt").exists()
    saved = json.loads((folder / "role.json").read_text(encoding="utf-8"))
    assert saved["track"] == "AI" and saved["domain"] == "joinacmehealth.com"
    # same job under another date folder is a duplicate
    again = fp.main(["https://jobs.ashbyhq.com/Acme-Health/abc-123", "--track", "AI", "--date", "Dec 21st"])
    assert again["summary"]["duplicates"] and not again["summary"]["written"]
    # and a contacts.csv row with the same job id
    C.DATA.mkdir(parents=True, exist_ok=True)
    (C.DATA / "contacts.csv").write_text('"created","req_id","to"\n"2026-12-19T10:00:00","abc-123","a@b.com"\n',
                                         encoding="utf-8")
    dups = fp.find_duplicates({"job_id": "abc-123"}, None, date.today(), C.ROOT / "nope", C.DATA)
    assert dups and dups[0]["where"] == "data/contacts.csv"


def test_never_fetches_linkedin():
    with pytest.raises(ValueError):
        fp.http_get("https://www.linkedin.com/jobs/view/1")


def test_date_label():
    assert fp.date_label(date(2026, 12, 20)) == "Dec 20th"
    assert fp.date_label(date(2026, 12, 1)) == "Dec 1st"
    assert fp.date_label(date(2026, 12, 22)) == "Dec 22nd"
    assert fp.date_label(date(2026, 12, 13)) == "Dec 13th"


# ---------- build_drafts ----------

CORE = ("As an AI Engineer I built a clinical screener that reviews patient records with auditable reasoning, "
        "and a GraphRAG layer that grounds each decision in linked evidence. On my own I built an agent that triages "
        "pull requests with tracing and approval gates before any write.")


def make_role_folder(tmp_path, workplace="onsite", location="New York City"):
    folder = tmp_path / "roles" / "Dec 20th" / "Acme - Applied AI Engineer"
    folder.mkdir(parents=True)
    (tmp_path / "resumes").mkdir()
    (tmp_path / "resumes" / "AI.pdf").write_bytes(b"%PDF")
    role = {"company": "Acme", "title": "Applied AI Engineer", "location": location, "track": "AI",
            "date": "Dec 20th", "job_id": "abc", "apply_link": "https://x/apply",
            "flags": {"workplace": {"mode": workplace}}}
    plan = {"core": CORE, "closer": "This role feels like a natural next step.",
            "contacts": [
                {"name": "Jane Doe", "title": "Head of Engineering", "contact_type": "hiring_manager",
                 "to": "jane@acme.com", "email_source": "apollo", "method": "codex+apollo",
                 "why_you": "I'm writing to you since you lead the engineering team building Acme's AI tools"},
                {"name": "Rob Roe", "first_name": "Rob", "title": "Technical Recruiter", "contact_type": "recruiter",
                 "to": "rob@acme.com", "email_source": "hunter", "method": "codex+hunter",
                 "why_you": "I'm writing to you since you recruit for Acme's engineering roles"}]}
    (folder / "role.json").write_text(json.dumps(role), encoding="utf-8")
    (folder / "email_plan.json").write_text(json.dumps(plan), encoding="utf-8")
    return folder


@pytest.fixture
def draft_env(tmp_path, monkeypatch):
    monkeypatch.setattr(C, "ROOT", tmp_path)
    monkeypatch.setattr(C, "load_config", lambda: CFG)
    return tmp_path


def test_build_drafts_assembles_and_validates(draft_env):
    folder = make_role_folder(draft_env)
    res = bd.main([str(folder)])
    assert res["ok"], res
    spec = json.loads((folder / "drafts.json").read_text(encoding="utf-8"))
    mgr, rec = spec["drafts"]
    assert spec["resume_track"] == "AI" and spec["req_id"] == "abc"
    assert mgr["contact_type"] == "manager" and rec["contact_type"] == "recruiter"
    assert mgr["body"].startswith("Hi Jane,\n\nHope you are doing well! I saw the Applied AI Engineer opening at Acme")
    assert "happy to relocate to New York." in mgr["body"]
    assert "quick chat about your team and the role?" in mgr["body"]
    assert "quick chat about the opportunity?" in rec["body"]
    assert mgr["body"].endswith("Best,\nTest\ntest.user@gmail.com")
    assert res["contacts"][0]["words"] <= 190 and res["contacts"][0]["words_to_cut"] == 0
    para = mgr["body"].split("\n\n")[2]
    assert para.startswith("I'm writing to you since") and CFG["experience_line"] in para


def test_build_drafts_no_relocation_for_remote_or_home_city(draft_env):
    folder = make_role_folder(draft_env, workplace="remote")
    bd.main([str(folder)])
    assert "relocate" not in (folder / "drafts.json").read_text(encoding="utf-8")
    assert bd.city_of("Boston, MA") == "Boston"
    role = {"flags": {"workplace": {"mode": "onsite"}}, "title": "T", "company": "C", "location": "Boston, MA"}
    body = bd.build_body({"first_name": "A", "why_you": "x"}, role, {"core": "y"}, CFG)
    assert "relocate" not in body


def test_build_drafts_reports_words_to_cut_and_refuses_overwrite(draft_env):
    folder = make_role_folder(draft_env)
    plan = json.loads((folder / "email_plan.json").read_text(encoding="utf-8"))
    plan["core"] = CORE + (" I also enjoy building reliable systems that people trust every day." * 8)
    (folder / "email_plan.json").write_text(json.dumps(plan), encoding="utf-8")
    res = bd.main([str(folder)])
    assert not res["ok"] and res["contacts"][0]["words_to_cut"] > 0
    with pytest.raises(SystemExit):
        bd.main([str(folder)])
    assert bd.main([str(folder), "--force"])["contacts"]


# ---------- parse_codex ----------

def test_parse_bare_table_fixture():
    jobs = pc.parse((FIX / "codex_blossom_bare_table.md").read_text(encoding="utf-8"))
    assert len(jobs) == 1 and jobs[0]["posting_link"] is None
    c = jobs[0]["contacts"]
    assert [x["name"] for x in c] == ["Alex Placeholder", "Sam Example", "Riley Sample", "Jordan Test", "Casey Mock"]
    assert c[0]["contact_type"] == "hiring_manager" and c[0]["link_to_role"] == "team"
    assert c[0]["evidence_urls"] == ["https://example.com/interview"]
    assert "founder interview" in c[0]["evidence"] and "](" not in c[0]["evidence"]
    assert c[0]["linkedin"] == "https://www.linkedin.com/in/alex-placeholder-000"
    assert c[0]["other_profile"] == "https://example.com/interview"
    assert c[1]["contact_type"] == "founder" and len(c[1]["evidence_urls"]) == 2 and c[1]["other_profile"] is None
    assert c[3]["linkedin"] is None and c[3]["other_profile"] == "https://www.example-health.com/team"
    assert c[4]["contact_type"] is None and c[4]["linkedin"] is None


def test_parse_sections_with_headings():
    text = """Here are the results.

### ML Engineer — Acme — Boston, MA — R-12
Posting link: https://job-boards.greenhouse.io/acme/jobs/12
Team / reports to (as stated or inferred): Reports to the Director of ML

| # | Full name | Current title | Contact type | Link to role | Evidence | Full LinkedIn URL | Other public profile |
|---|---|---|---|---|---|---|---|
| 1 | **Pat Person** | Director of ML | hiring_manager | direct | Named in posting | [LinkedIn](https://www.linkedin.com/in/pat) | |

### Data Scientist - Platform — Globex — Remote —
**Posting link:** [Greenhouse](https://job-boards.greenhouse.io/globex/jobs/7)

| # | Full name | Current title | Contact type | Link to role | Evidence | Full LinkedIn URL | Other public profile |
|---|---|---|---|---|---|---|---|
| 1 | Lee Recruiter | Technical Recruiter | Recruiter | broad | Profile says covers data roles | https://www.linkedin.com/in/lee | — |
| 2 | — | | | | | | |
Shortfall (if fewer than 5): Team not public.
"""
    jobs = pc.parse(text)
    assert len(jobs) == 2
    a, b = jobs
    assert (a["title"], a["company"], a["location"], a["req_id"]) == ("ML Engineer", "Acme", "Boston, MA", "R-12")
    assert a["posting_link"] == "https://job-boards.greenhouse.io/acme/jobs/12"
    assert a["team"].startswith("Reports to") and a["contacts"][0]["linkedin"] == "https://www.linkedin.com/in/pat"
    assert b["title"] == "Data Scientist - Platform" and b["company"] == "Globex"
    assert b["posting_link"] == "https://job-boards.greenhouse.io/globex/jobs/7"
    assert len(b["contacts"]) == 1 and b["contacts"][0]["contact_type"] == "recruiter"
    assert b["shortfall"] == "Team not public."


def test_parse_codex_writes_role_folder(tmp_path):
    folder = tmp_path / "role"
    folder.mkdir()
    pc.main([str(FIX / "codex_blossom_bare_table.md"), "--role-folder", str(folder)])
    data = json.loads((folder / "codex_contacts.json").read_text(encoding="utf-8"))
    assert len(data["contacts"]) == 5


@pytest.mark.parametrize("org,tenant,expected", [
    ("2100 NVIDIA USA", "nvidia", "NVIDIA"),
    ("4314 AstraZeneca Pharmaceuticals LP Company", "astrazeneca", "AstraZeneca"),
    ("Acme Widgets Inc.", "acmecareers", "Acme Widgets"),
    (None, "acme", "Acme"),
])
def test_clean_workday_company(org, tenant, expected):
    import fetch_posting as fp
    assert fp.clean_workday_company(org, tenant) == expected


def test_oracle_hcm_posting_and_overrides(web):
    routes, _ = web
    api = ('https://acme.fa.ocs.oraclecloud.com/hcmRestApi/resources/latest/recruitingCEJobRequisitionDetails'
           '?expand=all&onlyData=true&finder=ById;Id="555",siteNumber=CX_1')
    routes[api] = {"items": [{
        "Id": "555", "Title": "Data Science Analyst (Hybrid)", "PrimaryLocation": "Rochester, MN, United States",
        "ExternalPostedStartDate": "2026-12-15T13:37:24+00:00", "WorkplaceType": "",
        "ExternalDescriptionStr": "<p>Build models.</p><p>We will not sponsor visas for this position.</p>",
        "ExternalQualificationsStr": "<p>Master's degree and 1 year of experience.</p>",
        "requisitionFlexFields": [{"Prompt": "Compensation Detail", "Value": "$100,000 - $140,000 / year."},
                                  {"Prompt": "Union Job", "Value": "No"}]}]}
    url = "https://acme.fa.ocs.oraclecloud.com/hcmUI/CandidateExperience/en/sites/Acme-US/job/555"
    assert fp.detect(url) == ("oracle", {"host": "acme.fa.ocs.oraclecloud.com", "site": "Acme-US", "id": "555"})
    r = fp.build(url, "MLE", None, TODAY, company="Acme Health", domain="acme.edu")["role"]
    assert r["ats"] == "oracle" and r["req_id"] == "555" and r["company"] == "Acme Health"
    assert r["domain"] == "acme.edu" and r["domain_confidence"] == "high"
    assert r["compensation"].startswith("$100,000") and r["flags"]["workplace"]["mode"] == "hybrid"
    assert r["flags"]["work_authorization"]["no_sponsorship"]
    plain = fp.build(url, "MLE", None, TODAY)["role"]
    assert plain["company"] == "Acme"  # from the site name, "-US" dropped


def test_clean_title_and_visa_field():
    import fetch_posting as fp
    assert fp.clean_title("Data Scientist – Scientific Data Integration  (Hybrid)") == \
        "Data Scientist - Scientific Data Integration (Hybrid)"
    assert fp.clean_title("ML Engineer—Platform") == "ML Engineer - Platform"
    assert fp.clean_title("Cloud Engineer- Machine Learning") == "Cloud Engineer - Machine Learning"
    assert fp.clean_title("Sr. ML-Ops Engineer") == "Sr. ML-Ops Engineer"  # hyphenated words untouched
    f = fp.flags_for({"text": "Build pipelines.\n\nVISA Sponsorship:\nNo\nTravel Requirements:\n10%"}, TODAY)
    assert f["work_authorization"]["no_sponsorship"] is True
    f = fp.flags_for({"text": "Build pipelines.\n\nVISA Sponsorship:\nYes\n"}, TODAY)
    assert f["work_authorization"]["no_sponsorship"] is False


def test_check_private_flags_real_names_only():
    import check_private as cp
    terms = {"dana quill", "Quill", "Dana", "dquill@realco.com"}
    lines = [("a.py", "contact Dana Quill"), ("b.py", "jane@acme.com"),
             ("c.py", "mail dquill@realco.com"), ("d.py", "quilled is a different word"),
             ("e.py", "a quill pen; @pytest.dana.thing"), ("f.py", "Dana S.")]
    assert cp.find_leaks(lines, terms) == [("a.py", "Dana"), ("a.py", "Quill"), ("a.py", "dana quill"),
                                           ("c.py", "dquill@realco.com"), ("f.py", "Dana")]


def test_workable_posting(web):
    routes, _ = web
    routes["https://apply.workable.com/api/v2/accounts/acme/jobs/ABC123"] = {
        "title": "Data Scientist", "shortcode": "ABC123", "state": "published", "workplace": "remote",
        "published": "2026-12-15T00:00:00.000Z", "department": ["Data"],
        "location": {"city": "", "region": None, "country": "United States"},
        "description": "<p>Build risk models.</p>", "requirements": "<ul><li>Python and SQL.</li></ul>",
        "benefits": "<p>Stock options.</p>"}
    routes["https://apply.workable.com/api/v1/accounts/acme"] = {"name": "Acme Health", "url": "http://www.acme.com"}
    url = "https://apply.workable.com/acme/j/ABC123"
    assert fp.detect(url) == ("workable", {"account": "acme", "id": "ABC123"})
    assert fp.detect("https://acme.workable.com/j/ABC123")[0] == "workable"
    j = fp.fetch_workable(url, {"account": "acme", "id": "ABC123"})
    assert j["company"] == "Acme Health" and j["title"] == "Data Scientist" and j["remote"] is True
    assert j["location"] == "United States" and not j["closed"]
    assert ("ats_company_website", "http://www.acme.com") in j["website_sources"]
    assert "Python and SQL" in j["text"] and "Stock options" in j["text"]


@pytest.mark.parametrize("text,required", [
    ("Master’s degree or PhD in Computer Science or a related field.", False),
    ("MS or PhD in Statistics.", False),
    ("PhD in Machine Learning required.", True),
    ("PhD preferred.", False),
])
def test_phd_flag(text, required):
    import fetch_posting as fp
    assert fp.flags_for({"text": text}, TODAY)["phd"]["required"] is required
