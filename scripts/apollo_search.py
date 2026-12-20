"""Apollo People API Search: find people by company domain + title (+ location). Returns names
and titles only (no emails). Apollo's docs say this endpoint costs 0 credits and needs a master key.

Usage:
  apollo_search.py --company "Acme" --date "Dec 18th" --domain acme.com
                   --titles "recruiter" "talent acquisition" [--locations "Boston, MA"] [--per-page 25]
                   [--dry-run] [--user-approved-over-cap]
"""
from __future__ import annotations

import argparse

import requests

from common import cache_get, cache_put, check_cap, get_api_key, ledger_append, now_iso, print_json

URL = "https://api.apollo.io/api/v1/mixed_people/api_search"
SERVICE = "apollo"


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--company", required=True)
    p.add_argument("--date", required=True)
    p.add_argument("--domain", required=True)
    p.add_argument("--titles", nargs="+", required=True)
    p.add_argument("--locations", nargs="*", default=[])
    p.add_argument("--per-page", type=int, default=25)
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--user-approved-over-cap", action="store_true")
    a = p.parse_args()

    body = {"q_organization_domains_list": [a.domain], "person_titles": a.titles,
            "include_similar_titles": True, "per_page": a.per_page, "page": 1}
    if a.locations:
        body["person_locations"] = a.locations
    key = f"{a.domain.lower()}|{'/'.join(sorted(t.lower() for t in a.titles))}|{'/'.join(a.locations).lower()}"

    cached = cache_get(SERVICE, key)
    if cached is not None:
        ledger_append(SERVICE, {"timestamp": now_iso(), "service": SERVICE, "company": a.company, "date": a.date,
                                "lookup_key": key, "status": "cache_hit"})
        print_json({"cached": True, "people": cached})
        return
    check_cap(SERVICE, a.company, a.date, a.user_approved_over_cap)
    if a.dry_run:
        print_json({"dry_run": True, "would_post": body})
        return

    ledger_append(SERVICE, {"timestamp": now_iso(), "service": SERVICE, "company": a.company, "date": a.date,
                            "lookup_key": key, "input": str(body), "status": "attempt"})
    r = requests.post(URL, json=body, timeout=30,
                      headers={"X-Api-Key": get_api_key(SERVICE), "Content-Type": "application/json",
                               "Cache-Control": "no-cache"})
    if r.status_code >= 400:
        raise SystemExit(f"Apollo error {r.status_code}: {r.text[:300]}")
    people = [
        {"apollo_id": x.get("id"),
         "name": x.get("name") or " ".join(filter(None, (x.get("first_name"), x.get("last_name") or x.get("last_name_obfuscated")))),
         "title": x.get("title"),
         "organization": (x.get("organization") or {}).get("name"),
         "city": x.get("city"), "state": x.get("state"),
         "linkedin": x.get("linkedin_url")}
        for x in r.json().get("people", [])
    ]
    cache_put(SERVICE, key, people)
    print_json({"cached": False, "people": people})


if __name__ == "__main__":
    main()
