"""Fetch one job posting, save it to roles/<Date>/<Company - Title>/ and flag anything worth knowing.

Usage:
  fetch_posting.py URL --track AI|DS|FDE|MLE [--date "Dec 20th"] [--force] [--no-write]

ATS support (all free public endpoints):
  Ashby            api.ashbyhq.com/posting-api/job-board/<board>   (job matched by id; org website from the job page)
  Greenhouse       boards-api.greenhouse.io/v1/boards/<board>/jobs/<id>?content=true  (also ?gh_jid= on company sites)
  Lever            api.lever.co/v0/postings/<company>/<id>
  Workday          <host>/wday/cxs/<tenant>/<site>/job/<location>/<slug>
  SmartRecruiters  api.smartrecruiters.com/v1/companies/<company>/postings/<id>
  Oracle HCM       <host>/hcmRestApi/resources/latest/recruitingCEJobRequisitionDetails (job by id)
  Workable         apply.workable.com/api/v2/accounts/<account>/jobs/<shortcode>  (company name and site from
                   apply.workable.com/api/v1/accounts/<account>)
  anything else    the page itself (schema.org JobPosting if present, else text with tags stripped)

Writes posting.txt and role.json, then prints a short JSON summary. Never fetches linkedin.com.
Company email domain: taken from the ATS's company website, links in the posting, the careers page and published
addresses (never from a guess when the company links its own site), then confirmed by fetching the homepage and
checking it names the company. Lookalike domains the company does not link to are listed, never chosen.
Duplicate check: same job id or URL in data/contacts.csv or another role folder in the last 14 days; a duplicate is
reported and nothing is written unless --force.
"""
from __future__ import annotations

import argparse
import csv
import html
import json
import re
import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import requests

import common as C

UA = {"User-Agent": "Mozilla/5.0 (compatible; job-posting-fetcher)"}
TIMEOUT = 25
def tracks() -> list[str]:
    """Resume track names from config.json (resume_tracks); the user names one with each job."""
    try:
        return list(C.load_config().get("resume_tracks") or {})
    except SystemExit:
        return []
ATS_HOSTS = ("ashbyhq.com", "greenhouse.io", "lever.co", "myworkdayjobs.com", "myworkdaysite.com",
             "smartrecruiters.com", "workable.com", "bamboohr.com", "icims.com", "jobvite.com", "rippling.com",
             "gem.com", "dover.com", "wellfound.com", "ycombinator.com", "builtin.com", "indeed.com",
             "glassdoor.com", "ziprecruiter.com", "breezy.hr", "recruitee.com", "teamtailor.com", "pinpointhq.com")
NOT_COMPANY_HOSTS = ATS_HOSTS + (
    "linkedin.com", "twitter.com", "x.com", "facebook.com", "instagram.com", "youtube.com", "github.com",
    "medium.com", "google.com", "goo.gl", "bit.ly", "apple.com", "crunchbase.com", "tiktok.com", "glassdoor.co",
    "w3.org", "schema.org", "cloudflare.com", "googleapis.com", "gstatic.com", "datadoghq.com", "sentry.io",
    "eeoc.gov", "dol.gov", "e-verify.gov", "uscis.gov", "ashbyprd.com", "cloudfront.net", "amazonaws.com",
    "greenhouse.com", "lever.com", "workday.com", "gravatar.com", "typekit.net", "fonts.net", "vimeo.com",
    "notion.site", "notion.so", "calendly.com", "hubspot.com", "jsdelivr.net", "unpkg.com", "segment.com",
    "intercom.io", "wikipedia.org", "fortune.com", "techcrunch.com", "businesswire.com", "prnewswire.com",
)
STALE_DAYS = 60
DUP_DAYS = 14


# ---------- small helpers ----------

def http_get(url: str, as_json: bool = False):
    """GET a public URL. Returns parsed JSON / text, or None on 404 and errors (with the status)."""
    if "linkedin.com" in url:
        raise ValueError("never fetch linkedin.com")
    try:
        r = requests.get(url, headers=UA, timeout=TIMEOUT)
    except Exception as e:  # noqa: BLE001
        return None, f"error: {str(e)[:80]}"
    if r.status_code != 200:
        return None, r.status_code
    if as_json:
        try:
            return r.json(), 200
        except ValueError:
            return None, "bad_json"
    return r.text, 200


def strip_html(s: str) -> str:
    s = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", s or "")
    s = re.sub(r"(?i)<li[^>]*>", "\n - ", s)
    s = re.sub(r"(?i)<br\s*/?>|</(p|div|h[1-6]|li|ul|ol|tr|section)>", "\n", s)
    s = html.unescape(re.sub(r"<[^>]+>", "", s))
    s = s.replace("\xa0", " ")
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in s.splitlines()]
    out, blank = [], False
    for ln in lines:
        if not ln:
            if not blank and out:
                out.append("")
            blank = True
        else:
            out.append(ln)
            blank = False
    return "\n".join(out).strip()


def reg_domain(host_or_url: str) -> str:
    """example.co.uk / careers.example.com -> registrable domain (good enough without a suffix list)."""
    h = host_or_url.lower()
    if "://" in h:
        h = urlparse(h).hostname or ""
    h = h.split("@")[-1].strip(".").removeprefix("www.")
    parts = h.split(".")
    if len(parts) >= 3 and len(parts[-1]) == 2 and parts[-2] in {"co", "com", "ac", "org", "gov", "edu", "net"}:
        return ".".join(parts[-3:])
    return ".".join(parts[-2:]) if len(parts) >= 2 else h


def is_company_host(dom: str) -> bool:
    return bool(dom) and "." in dom and not any(dom == h or dom.endswith("." + h) for h in NOT_COMPANY_HOSTS)


def date_label(d: date) -> str:
    n = d.day
    suf = "th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{d.strftime('%b')} {n}{suf}"


def parse_date(s) -> date | None:
    if s is None or s == "":
        return None
    if isinstance(s, (int, float)):  # epoch ms (Lever)
        return datetime.fromtimestamp(s / 1000).date()
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", str(s))
    return date(int(m.group(1)), int(m.group(2)), int(m.group(3))) if m else None


def safe_name(s: str) -> str:
    s = re.sub(r'[<>:"/\\|?*\x00-\x1f]', " ", s)
    return re.sub(r"\s+", " ", s).strip().rstrip(".")[:120]


def ld_job_posting(page: str) -> dict | None:
    for m in re.finditer(r'(?is)<script[^>]+application/ld\+json[^>]*>(.*?)</script>', page or ""):
        try:
            d = json.loads(m.group(1).strip())
        except ValueError:
            continue
        for item in d if isinstance(d, list) else d.get("@graph", [d]):
            if isinstance(item, dict) and item.get("@type") == "JobPosting":
                return item
    return None


def page_links(page: str) -> list[str]:
    return re.findall(r'(?i)href=["\'](https?://[^"\'#\s]+)', page or "")


def emails_in(text: str) -> list[str]:
    found = re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", text or "")
    return sorted({e.lower() for e in found if not C.is_personal(e)})


def blank_job(ats: str, url: str) -> dict:
    return {"ats": ats, "company": None, "title": None, "location": None, "workplace_type": None, "remote": None,
            "published": None, "compensation": None, "apply_link": None, "job_link": url, "req_id": None,
            "job_id": None, "team": None, "department": None, "html": "", "text": "", "closed": False,
            "closed_reason": None, "website_sources": [], "page": ""}


# ---------- ATS detection and fetchers ----------

def detect(url: str) -> tuple[str, dict]:
    u = urlparse(url)
    host, parts = (u.hostname or "").lower(), [p for p in u.path.split("/") if p]
    q = parse_qs(u.query)
    if host.endswith("ashbyhq.com") and len(parts) >= 2:
        return "ashby", {"board": parts[0], "id": parts[1]}
    if "greenhouse.io" in host:
        if "jobs" in parts and parts.index("jobs") + 1 < len(parts):
            i = parts.index("jobs")
            return "greenhouse", {"board": parts[i - 1] if i else q.get("for", [""])[0], "id": parts[i + 1]}
        if "token" in q:
            return "greenhouse", {"board": q.get("for", [""])[0], "id": q["token"][0]}
    if "gh_jid" in q:
        return "greenhouse", {"board": None, "id": q["gh_jid"][0]}
    if host.endswith("lever.co") and len(parts) >= 2:
        return "lever", {"company": parts[0], "id": parts[1]}
    if ("myworkdayjobs.com" in host or "myworkdaysite.com" in host) and "job" in parts:
        i = parts.index("job")
        site = parts[i - 1]
        tenant = host.split(".")[0]
        return "workday", {"host": host, "tenant": tenant, "site": site, "rest": "/".join(parts[i + 1:])}
    if host.endswith("smartrecruiters.com") and len(parts) >= 2:
        return "smartrecruiters", {"company": parts[0], "id": parts[1].split("-")[0]}
    if host.endswith("oraclecloud.com") and "job" in parts and parts.index("job") + 1 < len(parts):
        site = parts[parts.index("sites") + 1] if "sites" in parts and parts.index("sites") + 1 < len(parts) else ""
        return "oracle", {"host": host, "site": site, "id": parts[parts.index("job") + 1]}
    if host == "apply.workable.com" and "j" in parts and parts.index("j") + 1 < len(parts):
        return "workable", {"account": parts[0], "id": parts[parts.index("j") + 1]}
    if host.endswith(".workable.com") and host != "apply.workable.com" and "j" in parts[:-1]:
        return "workable", {"account": host.split(".")[0], "id": parts[parts.index("j") + 1]}
    return "html", {}


def fetch_ashby(url: str, info: dict) -> dict:
    j = blank_job("ashby", url)
    j["job_id"] = j["req_id"] = info["id"]
    board, status = http_get(f"https://api.ashbyhq.com/posting-api/job-board/{info['board']}"
                             "?includeCompensation=true", as_json=True)
    job = next((x for x in (board or {}).get("jobs", []) if x.get("id") == info["id"]), None)
    page, _ = http_get(f"https://jobs.ashbyhq.com/{info['board']}/{info['id']}")
    j["page"] = page or ""
    app = {}
    m = re.search(r"window\.__appData\s*=\s*", page or "")
    if m:
        try:
            app, _ = json.JSONDecoder().raw_decode(page, m.end())
        except ValueError:
            app = {}
    org = app.get("organization") or {}
    lj_org = (ld_job_posting(page or "") or {}).get("hiringOrganization") or {}
    j["company"] = org.get("name") or lj_org.get("name") or info["board"].replace("-", " ")
    for site in (org.get("publicWebsite"), lj_org.get("sameAs")):
        if site:
            j["website_sources"].append(("ats_company_website", site))
    if not job:
        j["closed"], j["closed_reason"] = True, f"not on the Ashby board (board status {status})"
        return j
    comp = job.get("compensation") or {}
    j.update({
        "title": job.get("title"), "location": job.get("location"), "workplace_type": job.get("workplaceType"),
        "remote": job.get("isRemote"), "published": job.get("publishedAt"), "apply_link": job.get("applyUrl"),
        "job_link": job.get("jobUrl") or url, "team": job.get("team"), "department": job.get("department"),
        "compensation": comp.get("compensationTierSummary") or comp.get("scrapeableCompensationSalarySummary"),
        "html": job.get("descriptionHtml") or "", "text": job.get("descriptionPlain") or "",
    })
    return j


def fetch_greenhouse(url: str, info: dict) -> dict:
    j = blank_job("greenhouse", url)
    j["job_id"] = info["id"]
    board = info.get("board")
    if not board:  # embedded board on the company's own careers page (?gh_jid=)
        page, _ = http_get(url)
        j["page"] = page or ""
        m = re.search(r"greenhouse\.io/(?:embed/job_board(?:/js)?\?for=|)([A-Za-z0-9_-]+)", page or "")
        board = m.group(1) if m else None
        j["website_sources"].append(("careers_page_url", url))
        if not board:
            j["closed"], j["closed_reason"] = True, "could not find the Greenhouse board on the page"
            return j
    d, status = http_get(f"https://boards-api.greenhouse.io/v1/boards/{board}/jobs/{info['id']}"
                         "?content=true&pay_transparency=true", as_json=True)
    if not d:
        j["closed"], j["closed_reason"] = True, f"Greenhouse API returned {status}"
        return j
    meta, _ = http_get(f"https://boards-api.greenhouse.io/v1/boards/{board}", as_json=True)
    content = html.unescape(d.get("content") or "")
    pay = d.get("pay_input_ranges") or []
    comp = "; ".join(f"{p.get('title', '')} {p.get('min_cents', 0) // 100:,}-{p.get('max_cents', 0) // 100:,} "
                     f"{p.get('currency_type', '')}".strip() for p in pay) or None
    loc = (d.get("location") or {}).get("name")
    j.update({
        "company": d.get("company_name") or (meta or {}).get("name") or board,
        "title": d.get("title"), "location": loc, "published": d.get("first_published") or d.get("updated_at"),
        "job_link": d.get("absolute_url") or url, "apply_link": d.get("absolute_url") or url,
        "req_id": d.get("requisition_id") or d.get("internal_job_id"),
        "department": ", ".join(x.get("name", "") for x in d.get("departments") or []) or None,
        "team": ", ".join(x.get("name", "") for x in d.get("offices") or []) or None,
        "compensation": comp, "html": content, "text": strip_html(content),
    })
    if not j["page"]:
        page, _ = http_get(f"https://job-boards.greenhouse.io/{board}/jobs/{info['id']}")
        j["page"] = page or ""
    return j


def fetch_lever(url: str, info: dict) -> dict:
    j = blank_job("lever", url)
    j["job_id"] = info["id"]
    d, status = http_get(f"https://api.lever.co/v0/postings/{info['company']}/{info['id']}", as_json=True)
    if not d:
        j["closed"], j["closed_reason"] = True, f"Lever API returned {status}"
        return j
    cat = d.get("categories") or {}
    parts = [d.get("description") or ""] + [f"<h3>{x.get('text')}</h3><ul>{x.get('content')}</ul>"
                                            for x in d.get("lists") or []] + [d.get("additional") or ""]
    sal = d.get("salaryRange") or {}
    page, _ = http_get(d.get("hostedUrl") or url)
    title_m = re.search(r'(?i)<meta property="og:title" content="([^"]+)"', page or "")
    j.update({
        "company": info["company"].replace("-", " ").title(), "title": d.get("text"),
        "location": cat.get("location"), "workplace_type": d.get("workplaceType"),
        "remote": (d.get("workplaceType") == "remote") if d.get("workplaceType") else None,
        "published": d.get("createdAt"), "job_link": d.get("hostedUrl") or url, "apply_link": d.get("applyUrl"),
        "team": cat.get("team"), "department": cat.get("department"),
        "compensation": (f"{sal.get('min'):,}-{sal.get('max'):,} {sal.get('currency', '')} {sal.get('interval', '')}"
                         .strip() if sal.get("min") else None),
        "html": "".join(parts), "page": page or "",
    })
    j["text"] = strip_html(j["html"])
    if title_m and " - " in title_m.group(1):
        j["company"] = title_m.group(1).split(" - ")[0].strip()
    return j


LEGAL_WORDS = {"inc", "inc.", "llc", "lp", "l.p.", "ltd", "ltd.", "limited", "corp", "corp.", "corporation",
               "company", "co", "co.", "plc", "gmbh", "usa", "us", "u.s.", "na", "n.a."}


def clean_workday_company(org: str | None, tenant: str) -> str:
    """Workday often names the legal entity ('2100 NVIDIA USA', '4314 AstraZeneca Pharmaceuticals LP Company').

    Prefer the words of that name that spell the tenant ('nvidia' -> 'NVIDIA', 'astrazeneca' -> 'AstraZeneca');
    otherwise drop a leading entity code and trailing legal words.
    """
    if not org:
        return tenant.title()
    words = re.sub(r"^\d+\s+", "", org.strip()).split()
    target = re.sub(r"[^a-z0-9]", "", tenant.lower())
    for n in range(1, len(words) + 1):
        if re.sub(r"[^a-z0-9]", "", "".join(words[:n]).lower()) == target:
            return " ".join(words[:n])
    while len(words) > 1 and words[-1].lower().strip(",") in LEGAL_WORDS:
        words.pop()
    return " ".join(words) or tenant.title()


def fetch_workday(url: str, info: dict) -> dict:
    j = blank_job("workday", url)
    api = f"https://{info['host']}/wday/cxs/{info['tenant']}/{info['site']}/job/{info['rest']}"
    d, status = http_get(api, as_json=True)
    if not d or not d.get("jobPostingInfo"):
        j["closed"], j["closed_reason"] = True, f"Workday API returned {status}"
        return j
    p, org = d["jobPostingInfo"], d.get("hiringOrganization") or {}
    if org.get("url"):
        j["website_sources"].append(("ats_company_website", org["url"]))
    j.update({
        "company": clean_workday_company(org.get("name"), info["tenant"]), "title": p.get("title"),
        "location": p.get("location"), "remote": None, "workplace_type": p.get("remoteType"),
        "published": p.get("startDate"), "job_link": p.get("externalUrl") or url, "apply_link": p.get("externalUrl"),
        "req_id": p.get("jobReqId"), "job_id": p.get("jobReqId") or p.get("id"), "html": p.get("jobDescription", ""),
        "closed": not p.get("canApply", True), "closed_reason": None if p.get("canApply", True) else "canApply false",
    })
    j["text"] = strip_html(j["html"])
    return j


def fetch_oracle(url: str, info: dict) -> dict:
    """Oracle Cloud HCM candidate sites (public recruiting API; the site number doesn't matter for a job by id)."""
    j = blank_job("oracle", url)
    api = (f"https://{info['host']}/hcmRestApi/resources/latest/recruitingCEJobRequisitionDetails"
           f'?expand=all&onlyData=true&finder=ById;Id="{info["id"]}",siteNumber=CX_1')
    d, status = http_get(api, as_json=True)
    items = (d or {}).get("items") or []
    if not items:
        j["closed"], j["closed_reason"] = True, f"Oracle API returned {status}"
        return j
    p = items[0]
    flex = {(f.get("Prompt") or "").strip(): (f.get("Value") or "").strip() for f in p.get("requisitionFlexFields") or []}
    parts = [p.get("ExternalDescriptionStr"), p.get("ExternalResponsibilitiesStr"), p.get("ExternalQualificationsStr")]
    extra = "".join(f"<p><b>{k}:</b> {v}</p>" for k, v in flex.items()
                    if k in ("Remote worker", "Compensation Detail", "Schedule Details") and v)
    site = re.sub(r"[-_ ]?(US|USA|External|Careers?)$", "", info.get("site") or "", flags=re.I)
    j.update({
        "company": site.replace("-", " ").strip() or None, "title": p.get("Title"),
        "location": p.get("PrimaryLocation"), "workplace_type": p.get("WorkplaceType") or flex.get("Remote worker"),
        "remote": None, "published": p.get("ExternalPostedStartDate"), "job_link": url, "apply_link": url,
        "req_id": p.get("Id"), "job_id": p.get("Id"), "compensation": flex.get("Compensation Detail") or None,
        "department": p.get("JobFunction"), "html": "".join(x for x in parts if x) + extra,
    })
    title = (p.get("Title") or "").lower()
    if not j["workplace_type"] or "hybrid" in title:
        j["workplace_type"] = "Hybrid" if "hybrid" in title or "hybrid" in (j["html"] or "").lower()             else j["workplace_type"]
    j["text"] = strip_html(j["html"])
    return j


def fetch_smartrecruiters(url: str, info: dict) -> dict:
    j = blank_job("smartrecruiters", url)
    j["job_id"] = info["id"]
    d, status = http_get(f"https://api.smartrecruiters.com/v1/companies/{info['company']}/postings/{info['id']}",
                         as_json=True)
    if not d or d.get("active") is False:
        j["closed"], j["closed_reason"] = True, f"SmartRecruiters API returned {status}"
        if not d:
            return j
    loc = d.get("location") or {}
    secs = ((d.get("jobAd") or {}).get("sections") or {})
    body = "".join(f"<h3>{s.get('title', '')}</h3>{s.get('text', '')}" for s in secs.values() if isinstance(s, dict))
    j.update({
        "company": (d.get("company") or {}).get("name"), "title": d.get("name"),
        "location": ", ".join(x for x in (loc.get("city"), loc.get("region"), loc.get("country")) if x) or None,
        "remote": loc.get("remote"), "workplace_type": "Remote" if loc.get("remote") else
        ("Hybrid" if loc.get("hybrid") else None),
        "published": d.get("releasedDate"), "req_id": d.get("refNumber"),
        "department": (d.get("department") or {}).get("label"), "job_link": d.get("postingUrl") or url,
        "apply_link": d.get("applyUrl") or url, "html": body,
    })
    j["text"] = strip_html(body)
    return j


def fetch_workable(url: str, info: dict) -> dict:
    """Workable's public candidate API (the same JSON its job pages load)."""
    j = blank_job("workable", url)
    j["job_id"] = info["id"]
    base = "https://apply.workable.com/api"
    d, status = http_get(f"{base}/v2/accounts/{info['account']}/jobs/{info['id']}", as_json=True)
    if not d or not d.get("title"):
        j["closed"], j["closed_reason"] = True, f"Workable API returned {status}"
        return j
    acct, _ = http_get(f"{base}/v1/accounts/{info['account']}", as_json=True)
    acct = acct or {}
    if acct.get("url"):
        j["website_sources"].append(("ats_company_website", acct["url"]))
    loc = d.get("location") or {}
    parts = [d.get("description") or "", f"<h3>Requirements</h3>{d['requirements']}" if d.get("requirements") else "",
             f"<h3>Benefits</h3>{d['benefits']}" if d.get("benefits") else ""]
    wp = (d.get("workplace") or "").lower()
    j.update({
        "company": acct.get("name") or info["account"].replace("-", " ").title(), "title": d.get("title"),
        "location": ", ".join(x for x in (loc.get("city"), loc.get("region"), loc.get("country")) if x) or None,
        "workplace_type": wp.replace("_", " ").title() or None, "remote": True if wp == "remote" else d.get("remote"),
        "published": d.get("published"), "job_id": d.get("shortcode") or info["id"],
        "department": ", ".join(d.get("department") or []) or None,
        "job_link": url, "apply_link": f"https://apply.workable.com/{info['account']}/j/{info['id']}/apply/",
        "closed": d.get("state") not in (None, "published"),
        "closed_reason": None if d.get("state") in (None, "published") else f"state {d.get('state')}",
        "html": "".join(parts),
    })
    j["text"] = strip_html(j["html"])
    return j


def fetch_html(url: str, info: dict) -> dict:
    j = blank_job("html", url)
    page, status = http_get(url)
    if not page:
        j["closed"], j["closed_reason"] = True, f"page returned {status}"
        return j
    j["page"] = page
    j["website_sources"].append(("careers_page_url", url))
    lj = ld_job_posting(page)
    if lj:
        org = lj.get("hiringOrganization") or {}
        if isinstance(org, dict) and (org.get("sameAs") or org.get("url")):
            j["website_sources"].append(("ats_company_website", org.get("sameAs") or org.get("url")))
        loc = lj.get("jobLocation")
        loc = loc[0] if isinstance(loc, list) and loc else loc
        addr = (loc or {}).get("address") if isinstance(loc, dict) else None
        sal = (lj.get("baseSalary") or {}).get("value") if isinstance(lj.get("baseSalary"), dict) else None
        j.update({
            "company": org.get("name") if isinstance(org, dict) else None, "title": lj.get("title"),
            "location": ", ".join(x for x in ((addr or {}).get("addressLocality"), (addr or {}).get("addressRegion"))
                                  if x) or None if isinstance(addr, dict) else None,
            "remote": lj.get("jobLocationType") == "TELECOMMUTE" or None, "published": lj.get("datePosted"),
            "compensation": (f"{sal.get('minValue')}-{sal.get('maxValue')} {sal.get('unitText', '')}".strip()
                             if isinstance(sal, dict) and sal.get("minValue") else None),
            "req_id": (lj.get("identifier") or {}).get("value") if isinstance(lj.get("identifier"), dict) else None,
            "html": lj.get("description") or "",
        })
        j["text"] = strip_html(html.unescape(j["html"]))
    else:
        t = re.search(r"(?is)<title>(.*?)</title>", page)
        j["title"] = html.unescape(t.group(1)).strip() if t else None
        body = re.search(r"(?is)<main[^>]*>(.*?)</main>", page) or re.search(r"(?is)<body[^>]*>(.*)</body>", page)
        j["text"] = strip_html(body.group(1) if body else page)
    j["apply_link"] = url
    if not j["company"]:
        site = re.search(r'(?i)<meta property="og:site_name" content="([^"]+)"', page)
        j["company"] = html.unescape(site.group(1)) if site else reg_domain(url).split(".")[0].title()
    return j


FETCHERS = {"ashby": fetch_ashby, "greenhouse": fetch_greenhouse, "lever": fetch_lever, "workday": fetch_workday,
            "smartrecruiters": fetch_smartrecruiters, "oracle": fetch_oracle, "workable": fetch_workable,
            "html": fetch_html}


# ---------- company email domain ----------

def company_tokens(company: str) -> list[str]:
    generic = {"inc", "llc", "ltd", "corp", "co", "the", "group", "labs", "lab", "ai", "health", "technologies",
               "technology", "tech", "systems", "software", "hq", "io", "company", "careers", "jobs"}
    toks = [t for t in re.sub(r"[^a-z0-9 ]", " ", (company or "").lower()).split() if t]
    distinctive = [t for t in toks if t not in generic and len(t) > 1]
    return distinctive or toks


def homepage_names_company(dom: str, company: str) -> tuple[bool, str | None]:
    page, status = http_get(f"https://{dom}/")
    if not page:
        page, status = http_get(f"https://www.{dom}/")
    if not page:
        return False, f"homepage returned {status}"
    low = re.sub(r"\s+", " ", page.lower())
    toks = company_tokens(company)
    ok = bool(toks) and (all(t in low for t in toks) or "".join(toks) in low)
    return ok, None if ok else "homepage does not mention the company name"


def find_domain(job: dict) -> dict:
    """Collect candidate domains from the company's own links, then confirm with the homepage."""
    votes: dict[str, list[str]] = {}

    def add(kind: str, url_or_host: str):
        d = reg_domain(url_or_host)
        if is_company_host(d):
            votes.setdefault(d, [])
            if kind not in votes[d]:
                votes[d].append(kind)

    for kind, u in job["website_sources"]:
        add(kind, u)
    for u in page_links(job.get("html")):
        add("posting_link", u)
    for e in emails_in(job.get("text")):
        add("published_email", e)
    page = job.get("page") or ""
    for u in page_links(page):
        add("careers_page_link", u)
    for e in emails_in(strip_html(page)) if page else []:
        add("published_email", e)

    strong = {"ats_company_website", "posting_link", "published_email", "careers_page_url"}
    toks = company_tokens(job.get("company") or "")
    ranked = sorted(votes.items(), key=lambda kv: (-sum(k in strong for k in kv[1]),
                                                     -any(t in kv[0] for t in toks), -len(kv[1])))
    # careers-page links alone include vendors; keep only those that look like the company
    ranked = [(d, k) for d, k in ranked if set(k) & strong or any(t in d.replace("-", "") for t in toks)]
    result = {"domain": None, "domain_confidence": "none", "domain_evidence": [], "domain_alternatives": [],
              "domain_note": None}
    for d, kinds in ranked[:4]:
        ok, why = homepage_names_company(d, job.get("company") or "")
        if ok and result["domain"] is None:
            strong_kinds = set(kinds) & strong
            result.update({"domain": d, "domain_evidence": kinds + ["homepage names the company"],
                           "domain_confidence": "high" if strong_kinds else "medium"})
        elif result["domain"] is None and why:
            result["domain_alternatives"].append({"domain": d, "evidence": kinds, "rejected": why})
        else:
            result["domain_alternatives"].append({"domain": d, "evidence": kinds})
    if result["domain"] is None and ranked:
        d, kinds = ranked[0]
        result.update({"domain": d, "domain_evidence": kinds, "domain_confidence": "low",
                       "domain_note": "homepage check failed; confirm the domain by hand"})
    if result["domain"] is None:  # nothing linked: list a guess but never pick it
        guess = "".join(company_tokens(job.get("company") or "")) + ".com"
        result["domain_note"] = (f"no company website linked; {guess} is only a guess and may be a lookalike, "
                                 "find the domain the company's own careers page uses")
    return result


# ---------- screening flags and people ----------

NUM = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10}
SCHOOLS = r"\b(MIT|Stanford|Harvard|Berkeley|Carnegie Mellon|CMU|Princeton|Caltech|Ivy League|IIT|Oxford|Cambridge|" \
          r"top[- ](?:\d+|tier)[^.]{0,30}(?:school|universit|program|college)s?|tier[- ]1 (?:school|universit)\w*)"


def sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+|\n+", text or "")
    return [p.strip(" -•\t") for p in parts if p.strip(" -•\t")]


def flags_for(job: dict, today: date) -> dict:
    text = job.get("text") or ""
    # EEO / legal boilerplate mentions citizenship, sponsorship and visas without requiring anything
    sents = [s for s in sentences(text) if not re.search(
        r"(?i)equal (?:employment )?opportunity|regardless of|without regard to|discriminat|protected (?:veteran|class)|"
        r"pay transparency|e-verify|reasonable accommodation", s)]
    f: dict = {}

    years = []
    for s in sents:
        if re.search(r"(?i)\byears?\b", s) and re.search(r"(?i)experience|background|industry", s):
            m = re.search(r"(?i)(\d{1,2}|" + "|".join(NUM) + r")\s*\+?\s*(?:(?:-|–|to)\s*(\d{1,2})\s*\+?\s*)?years?",
                          s)
            if m:
                lo = m.group(1).lower()
                years.append({"min_years": NUM.get(lo, int(lo) if lo.isdigit() else None), "text": s[:220]})
    if years:
        f["years_experience"] = years

    auth = [s[:220] for s in sents if re.search(
        r"(?i)authori[sz]ed to work|work authori[sz]ation|sponsor|visa|right to work|employment eligibility", s)]
    if auth:
        no_sponsor = any(re.search(r"(?i)(not|unable to|cannot|can't|won't|will not|no)\b[^.]{0,40}sponsor|"
                                   r"without[^.]{0,30}sponsorship", s) for s in auth)
        # Workday field style: "VISA Sponsorship:" with "No" on the next line
        field = re.search(r"(?i)visa\s+sponsorship\s*:?\s*\n?\s*(yes|no)\b", text)
        if field:
            auth.append(f"VISA Sponsorship: {field.group(1).title()}")
            no_sponsor = no_sponsor or field.group(1).lower() == "no"
        f["work_authorization"] = {"text": auth, "no_sponsorship": no_sponsor}

    cit = [s[:220] for s in sents if re.search(
        r"(?i)u\.?s\.? citizen|us citizenship|citizenship|security clearance|\bclearance\b|ts/sci|\bitar\b|"
        r"green card|permanent resident", s)]
    if cit:
        f["citizenship_or_clearance"] = cit

    phd = [s for s in sents if re.search(r"(?i)\bph\.?\s?d\b|doctorate", s)]
    if phd:
        req = any(not re.search(r"(?i)prefer|plus|bonus|nice|ideal|or equivalent|or (?:a )?master|a plus"
                                r"|master\W?s(?: degree)?(?: \([^)]*\))?,? or\b|\bm\.?s\.?,? or\b", s)
                  for s in phd)
        f["phd"] = {"required": req, "text": [s[:220] for s in phd]}

    school = [s[:220] for s in sents if re.search(r"(?i)degree|graduate|b\.?s\.?|m\.?s\.?|ph\.?d", s)
              and re.search(SCHOOLS, s)]
    if school:
        f["degree_names_schools"] = school

    days = None
    for s in sents:
        m = re.search(r"(?i)\b(\d|" + "|".join(NUM) + r")\s*(?:\+\s*)?days?\s*(?:a|per|/|each|every)\s*week", s)
        if m:
            days = {"days_per_week": NUM.get(m.group(1).lower(), int(m.group(1)) if m.group(1).isdigit() else None),
                    "text": s[:220]}
            break
    wt = (job.get("workplace_type") or "").lower().replace("-", "")
    mode = ("remote" if job.get("remote") or "remote" in wt else "hybrid" if "hybrid" in wt else
            "onsite" if "onsite" in wt or "office" in wt else None)
    mode_text = None
    if not mode:
        for word, pat in (("hybrid", r"(?i)\bhybrid\b"), ("onsite", r"(?i)\bon-?site\b|in-person|in (?:the )?office"),
                          ("remote", r"(?i)\bremote(?:ly)?\b")):
            hit = next((s for s in sents if re.search(pat, s)), None)
            if hit:
                mode, mode_text = word, hit[:220]
                break
    if days and days["days_per_week"] and days["days_per_week"] >= 5 and mode in (None, "hybrid"):
        mode = "onsite"
    f["workplace"] = {"mode": mode, **({"mode_from_text": mode_text} if mode_text else {}), **(days or {})}

    pub = parse_date(job.get("published"))
    if pub:
        age = (today - pub).days
        if age > STALE_DAYS:
            f["stale_posting"] = {"age_days": age}
    if job.get("closed"):
        f["closed"] = job.get("closed_reason") or True
    return f


ROLE_WORDS = r"(?:Head|Director|VP|Vice President|Manager|Lead|Chief|CTO|CEO|Founder|Recruiter|Talent)"


def people_named(text: str) -> list[dict]:
    out, seen = [], set()
    pats = [
        r"(?:report(?:s|ing)? (?:directly )?to|led by|work(?:ing)? (?:closely |directly )?with|managed by|"
        r"hiring manager(?: is|:)|recruiter(?: is|:)|contact|reach out to|founded by)\s+"
        r"((?:[A-Z][a-z]+(?:[- ][A-Z][a-z]+){1,2})|(?:(?:our|the|a) )?" + ROLE_WORDS + r"[A-Za-z ,&]{0,40})",
    ]
    for p in pats:
        for m in re.finditer(p, text or ""):
            who = m.group(1).strip(" ,.")
            if who.lower() in seen or who.split()[0] in {"Our", "The", "We", "You"} and len(who.split()) < 2:
                continue
            seen.add(who.lower())
            start = max(0, m.start() - 60)
            out.append({"who": who, "context": re.sub(r"\s+", " ", text[start:m.end() + 40]).strip()})
    generic = r"^(accommodat|accessib|careers?|jobs?|recruit|talent|hr|people|privacy|legal|info|hello|support|" \
              r"apply|applications?|hiring|benefits|security|noreply|no-reply)"
    for e in emails_in(text):
        if e not in seen and not re.match(generic, e):
            seen.add(e)
            out.append({"who": e, "context": "email published in the posting"})
    return out[:10]


# ---------- duplicates ----------

def find_duplicates(job: dict, folder: Path | None, today: date, roles_dir: Path, data_dir: Path) -> list[dict]:
    keys = {str(x).lower() for x in (job.get("job_id"), job.get("req_id")) if x}
    urls = {u.lower().rstrip("/") for u in (job.get("job_link"), job.get("apply_link"), job.get("source_url")) if u}
    urls |= {u.removesuffix("/application") for u in urls}
    cutoff = today - timedelta(days=DUP_DAYS)
    dups = []

    def hit(values) -> bool:
        for v in values:
            v = str(v or "").lower().rstrip("/")
            if v and (v in keys or v in urls or v.removesuffix("/application") in urls):
                return True
        return False

    contacts = data_dir / "contacts.csv"
    if contacts.exists():
        with contacts.open(newline="", encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                created = parse_date(r.get("created"))
                if created and created >= cutoff and hit(r.values()):
                    dups.append({"where": "data/contacts.csv", "to": r.get("to"), "created": r.get("created")})
    if roles_dir.exists():
        for f in list(roles_dir.glob("*/*/role.json")) + list(roles_dir.glob("*/*/drafts.json")):
            if folder and f.parent.resolve() == folder.resolve() and f.name == "role.json":
                continue
            when = datetime.fromtimestamp(f.stat().st_mtime).date()
            if when < cutoff:
                continue
            try:
                d = json.loads(f.read_text(encoding="utf-8"))
            except ValueError:
                continue
            if hit([d.get("job_id"), d.get("req_id"), d.get("job_link"), d.get("apply_link"), d.get("source_url")]):
                dups.append({"where": str(f.relative_to(roles_dir.parent)), "modified": when.isoformat()})
    return dups


# ---------- main ----------

def clean_title(title: str | None) -> str | None:
    """En and em dashes become plain hyphens (emails may not contain them) and spaces are collapsed."""
    if not title:
        return title
    title = re.sub(r"\s*[–—]\s*", " - ", title)
    title = re.sub(r"(?<=\w)-\s+|\s+-(?=\w)", " - ", title)  # "Engineer- ML" / "Engineer -ML"
    return re.sub(r"\s+", " ", title).strip()


def build(url: str, track: str, date_lbl: str | None, today: date | None = None,
          company: str | None = None, domain: str | None = None) -> dict:
    today = today or date.today()
    ats, info = detect(url)
    job = FETCHERS[ats](url, info)
    if company:  # the user's name for the employer beats whatever the ATS says
        job["company"] = company
    job["title"] = clean_title(job.get("title"))
    job["source_url"] = url
    pub = parse_date(job.get("published"))
    dom = find_domain(job) if not job["closed"] or job.get("company") else {}
    if domain:
        dom = {**dom, "domain": domain.lower().strip(), "domain_confidence": "high",
               "domain_note": "set by hand with --domain"}
    role = {
        "company": job.get("company"), "title": job.get("title"), "location": job.get("location"),
        "workplace_type": job.get("workplace_type"), "remote": job.get("remote"),
        "published": pub.isoformat() if pub else None, "age_days": (today - pub).days if pub else None,
        "compensation": job.get("compensation"), "apply_link": job.get("apply_link"),
        "job_link": job.get("job_link"), "source_url": url, "ats": ats, "req_id": job.get("req_id"),
        "job_id": job.get("job_id"), "track": track, "team": job.get("team"), "department": job.get("department"),
        "people_named": people_named(job.get("text") or ""), **dom,
        "flags": flags_for(job, today), "date": date_lbl or date_label(today), "fetched_at": C.now_iso(),
    }
    return {"role": role, "text": job.get("text") or ""}


def main(argv=None) -> dict:
    p = argparse.ArgumentParser()
    p.add_argument("url")
    p.add_argument("--track", required=True, choices=tracks() or None,
                   help="one of the resume_tracks names in config.json")
    p.add_argument("--date")
    p.add_argument("--force", action="store_true", help="write even if it looks like a duplicate")
    p.add_argument("--no-write", action="store_true", help="print the summary only")
    p.add_argument("--company", help="employer name, when the ATS gives a legal entity or none")
    p.add_argument("--domain", help="email domain, when it is already known (e.g. from published addresses)")
    a = p.parse_args(argv)
    if "linkedin.com" in a.url:
        sys.exit("LinkedIn job links can't be fetched; paste the company's own posting (ATS) link instead.")
    today = date.today()
    res = build(a.url, a.track, a.date, today, company=a.company, domain=a.domain)
    role = res["role"]
    roles_dir = C.ROOT / "roles"
    folder = roles_dir / role["date"] / safe_name(f"{role['company'] or 'Unknown'} - {role['title'] or 'Unknown'}")
    role["duplicates"] = find_duplicates(role, folder, today, roles_dir, C.DATA)
    written = False
    if not a.no_write and (a.force or not role["duplicates"]) and role["title"]:
        folder.mkdir(parents=True, exist_ok=True)
        header = f"{role['title']}\n{role['company']} | {role['location']} | {role['job_link']}\n\n"
        (folder / "posting.txt").write_text(header + res["text"] + "\n", encoding="utf-8")
        (folder / "role.json").write_text(json.dumps(role, indent=2, ensure_ascii=False), encoding="utf-8")
        written = True
    summary = {
        "folder": str(folder.relative_to(C.ROOT)), "written": written, "company": role["company"],
        "title": role["title"], "ats": role["ats"], "location": role["location"],
        "workplace": role["flags"].get("workplace"), "published": role["published"], "age_days": role["age_days"],
        "compensation": role["compensation"], "domain": role.get("domain"),
        "domain_confidence": role.get("domain_confidence"), "domain_note": role.get("domain_note"),
        "flags": {k: v for k, v in role["flags"].items() if k != "workplace"},
        "people_named": [x["who"] for x in role["people_named"]], "duplicates": role["duplicates"],
    }
    C.print_json(summary)
    return {"summary": summary, "role": role}


if __name__ == "__main__":
    main()
