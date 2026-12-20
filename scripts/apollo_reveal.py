"""Apollo People Match: reveal a known person's work email (uses 1 Apollo credit per reveal).

Usage:
  apollo_reveal.py --company "Acme" --date "Dec 20th" --apollo-id 60f90f186a2cb7000125e301
  apollo_reveal.py --company "Acme" --date "Dec 20th" --first Jane --last Doe --domain acme.com
Common flags: [--organization "Acme Inc"] [--dry-run] [--user-approved-over-cap]
Personal emails are never requested, and any that come back are discarded.
"""
from __future__ import annotations

import argparse

import requests

import common as C

URL = "https://api.apollo.io/api/v1/people/match"
SERVICE = "apollo"


def _clean_email(email: str | None) -> tuple[str | None, bool]:
    """(work email or None, personal_discarded)."""
    if not email or "@" not in email or email.lower().startswith("email_not_unlocked"):
        return None, False
    if C.is_personal(email):
        return None, True
    return email.strip(), False


def reveal(company: str, date: str, apollo_id: str | None = None, first: str | None = None,
           last: str | None = None, domain: str | None = None, organization: str | None = None,
           dry_run: bool = False, over_cap: bool = False) -> dict:
    body = {"reveal_personal_emails": False, "reveal_phone_number": False}
    if apollo_id:
        body["id"] = apollo_id
        key = f"id:{apollo_id}"
    else:
        if not (first and last and (domain or organization)):
            raise ValueError("need --apollo-id, or --first --last and --domain/--organization")
        body.update({"first_name": first, "last_name": last})
        if domain:
            body["domain"] = domain
        if organization:
            body["organization_name"] = organization
        key = f"name:{C.norm(first + ' ' + last)}@{(domain or C.norm(organization)).lower()}"

    cached = C.cache_get(SERVICE, key)
    if cached is not None:
        C.ledger_append(SERVICE, {"timestamp": C.now_iso(), "service": SERVICE, "company": company,
                                  "date": date, "lookup_key": key, "status": "cache_hit"})
        return {**cached, "cached": True}
    if C.cap_reached(SERVICE, company, date) and not over_cap:
        return {"status": "cap_reached", "email": None}
    if dry_run:
        return {"status": "dry_run", "email": None, "would_post": body}

    C.ledger_append(SERVICE, {"timestamp": C.now_iso(), "service": SERVICE, "company": company, "date": date,
                              "lookup_key": key, "input": str({k: v for k, v in body.items() if k != 'id'}),
                              "status": "attempt"})
    r = requests.post(URL, json=body, timeout=60,
                      headers={"X-Api-Key": C.get_api_key(SERVICE), "Content-Type": "application/json",
                               "Cache-Control": "no-cache"})
    if r.status_code >= 400:
        raise RuntimeError(f"Apollo error {r.status_code}: {r.text[:300]}")
    p = r.json().get("person") or {}
    email, discarded = _clean_email(p.get("email"))
    result = {
        "status": "found" if email else "not_found",
        "name": p.get("name") or " ".join(x for x in (p.get("first_name"), p.get("last_name")) if x),
        "title": p.get("title"),
        "organization": (p.get("organization") or {}).get("name"),
        "email": email,
        "email_status": p.get("email_status") if email else None,
        "linkedin_url": p.get("linkedin_url"),
        "personal_email_discarded": discarded,
    }
    C.cache_put(SERVICE, key, result)
    C.ledger_append(SERVICE, {"timestamp": C.now_iso(), "service": SERVICE, "company": company, "date": date,
                              "lookup_key": key, "status": "result",
                              "result_summary": f"{result['status']} {result['email_status'] or ''}".strip()})
    return {**result, "cached": False}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--company", required=True)
    p.add_argument("--date", required=True)
    p.add_argument("--apollo-id")
    p.add_argument("--first")
    p.add_argument("--last")
    p.add_argument("--domain")
    p.add_argument("--organization")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--user-approved-over-cap", action="store_true")
    a = p.parse_args()
    C.print_json(reveal(a.company, a.date, a.apollo_id, a.first, a.last, a.domain, a.organization,
                        a.dry_run, a.user_approved_over_cap))


if __name__ == "__main__":
    main()
