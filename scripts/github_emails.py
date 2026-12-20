"""Find a person's published work email in public GitHub commit data (free, no API key).

Usage:
  github_emails.py --name "Jane Doe" --domain acme.com

Searches commits whose author name matches the person and keeps only addresses at the company's domain
(personal and noreply addresses are dropped and not printed). The address with the most commits is returned as
"best", with the repos and the latest commit date as its source. Commit data can be years old: the person's
current employment still needs its own check (find_email.py reports employment_confirmed separately).

Unauthenticated GitHub search allows about 10 requests a minute; results are cached in data/cache/github.json.
"""
from __future__ import annotations

import argparse
from collections import defaultdict

import requests

import common as C

SEARCH = "https://api.github.com/search/commits"


def _at_domain(email: str, domain: str) -> bool:
    host = email.rsplit("@", 1)[-1].lower()
    domain = domain.lower().strip()
    return host == domain or host.endswith("." + domain)


def find(name: str, domain: str) -> dict:
    key = f"{C.norm(name)}|{domain.lower()}"
    cached = C.cache_get("github", key)
    if cached is not None:
        return {**cached, "cached": True}

    r = requests.get(SEARCH, params={"q": f'author-name:"{name}"', "sort": "author-date", "order": "desc",
                                     "per_page": 100},
                     headers={"Accept": "application/vnd.github+json", "User-Agent": "cold-email-research"},
                     timeout=30)
    if r.status_code in (403, 429):
        return {"name": name, "domain": domain, "status": "rate_limited", "best": None, "work_emails": []}
    r.raise_for_status()

    found: dict[str, dict] = defaultdict(lambda: {"commits": 0, "repos": set(), "latest": ""})
    ignored = 0
    for item in r.json().get("items", []):
        author = (item.get("commit") or {}).get("author") or {}
        email = (author.get("email") or "").strip().lower()
        if C.norm(author.get("name")) != C.norm(name) or not email:
            continue
        if "noreply" in email or C.is_personal(email) or not _at_domain(email, domain):
            ignored += 1
            continue
        f = found[email]
        f["commits"] += 1
        f["repos"].add((item.get("repository") or {}).get("full_name", ""))
        f["latest"] = max(f["latest"], (author.get("date") or "")[:10])

    work = sorted(({"email": e, "commits": v["commits"], "repos": sorted(x for x in v["repos"] if x)[:5],
                    "latest": v["latest"]} for e, v in found.items()), key=lambda x: -x["commits"])
    best = work[0] if work else None
    out = {
        "name": name, "domain": domain, "status": "found" if best else "not_found",
        "best": best["email"] if best else None,
        "source": (f"GitHub commits: {', '.join(best['repos'][:2])} (latest {best['latest']})" if best else None),
        "several_work_emails": len(work) > 1,
        "work_emails": work, "other_emails_ignored": ignored,
    }
    C.cache_put("github", key, out)
    return {**out, "cached": False}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--name", required=True)
    p.add_argument("--domain", required=True)
    a = p.parse_args()
    C.print_json(find(a.name, a.domain))


if __name__ == "__main__":
    main()
