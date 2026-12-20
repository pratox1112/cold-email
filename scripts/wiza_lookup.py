"""Wiza work-email lookup with guardrails (ledger before each call, cache, per-company cap).

Usage:
  wiza_lookup.py --company "Acme" --date "Dec 18th" --name "Jane Doe" [--linkedin URL] [--domain acme.com]
                 [--user-approved-over-cap] [--dry-run]
  wiza_lookup.py --credits
Note: the response parsing is written defensively; confirm field names on the first real call.
"""
from __future__ import annotations

import argparse
import sys
import time

import requests

from common import cache_get, cache_put, check_cap, get_api_key, ledger_append, norm, now_iso, print_json

BASE = "https://wiza.co/api"
SERVICE = "wiza"


def headers():
    return {"Authorization": f"Bearer {get_api_key(SERVICE)}", "Content-Type": "application/json"}


def extract(data: dict) -> dict:
    """Keep only the fields we're allowed to keep."""
    email, status = data.get("email"), data.get("email_status")
    for e in data.get("emails") or []:
        if (e.get("email_type") or e.get("type")) == "work":
            email, status = e.get("email"), e.get("email_status") or e.get("status")
            break
    return {
        "status": data.get("status"),
        "wiza_matched_name": data.get("name") or data.get("full_name"),
        "wiza_company": data.get("company") or data.get("company_name"),
        "wiza_title": data.get("title"),
        "email": email,
        "email_status": status,
    }


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--company")
    p.add_argument("--date")
    p.add_argument("--name")
    p.add_argument("--linkedin")
    p.add_argument("--domain")
    p.add_argument("--credits", action="store_true")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--user-approved-over-cap", action="store_true")
    a = p.parse_args()

    if a.credits:
        r = requests.get(f"{BASE}/meta/credits", headers=headers(), timeout=30)
        r.raise_for_status()
        print_json(r.json())
        return
    if not (a.company and a.date and a.name):
        p.error("--company, --date and --name are required")

    key = f"url:{a.linkedin.rstrip('/').lower()}" if a.linkedin else f"name:{norm(a.name)}@{norm(a.company)}"
    cached = cache_get(SERVICE, key)
    if cached:
        ledger_append(SERVICE, {"timestamp": now_iso(), "service": SERVICE, "company": a.company, "date": a.date,
                                "lookup_key": key, "input": a.name, "status": "cache_hit"})
        print_json({**cached, "cached": True})
        return

    check_cap(SERVICE, a.company, a.date, a.user_approved_over_cap)

    if a.linkedin:
        reveal = {"profile_url": a.linkedin}
    elif a.domain:
        reveal = {"full_name": a.name, "domain": a.domain}
    else:
        reveal = {"full_name": a.name, "company": a.company}
    body = {"individual_reveal": reveal, "enrichment_level": "partial",
            "email_options": {"accept_work": True, "accept_personal": False}}

    if a.dry_run:
        print_json({"dry_run": True, "would_post": body, "lookup_key": key})
        return

    ledger_append(SERVICE, {"timestamp": now_iso(), "service": SERVICE, "company": a.company, "date": a.date,
                            "lookup_key": key, "input": str(reveal), "status": "attempt"})
    r = requests.post(f"{BASE}/individual_reveals", json=body, headers=headers(), timeout=30)
    r.raise_for_status()
    rid = (r.json().get("data") or {}).get("id")
    if not rid:
        sys.exit(f"Unexpected Wiza response: {r.text[:300]}")

    data = {}
    for _ in range(40):  # ~2 minutes
        time.sleep(3)
        g = requests.get(f"{BASE}/individual_reveals/{rid}", headers=headers(), timeout=30)
        g.raise_for_status()
        data = g.json().get("data") or {}
        if data.get("is_complete") or data.get("status") in ("finished", "failed"):
            break

    result = extract(data)
    cache_put(SERVICE, key, result)
    ledger_append(SERVICE, {"timestamp": now_iso(), "service": SERVICE, "company": a.company, "date": a.date,
                            "lookup_key": key, "input": a.name, "status": "result",
                            "result_summary": f"{result['email_status']} {result['wiza_matched_name']}"})
    print_json(result)


if __name__ == "__main__":
    main()
