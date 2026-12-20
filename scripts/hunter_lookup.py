"""Hunter.io: domain search (people + emails at a company), email finder and email verifier, with guardrails.

Usage:
  hunter_lookup.py domain --company "Acme" --date "Dec 18th" --domain acme.com [--department hr] [--limit 10]
  hunter_lookup.py find   --company "Acme" --date "Dec 18th" --domain acme.com --name "Jane Doe"
  hunter_lookup.py verify --company "Acme" --date "Dec 18th" --email jane@acme.com     (0.5 credit)
  hunter_lookup.py account          (remaining quota, free)
Common flags: --dry-run, --user-approved-over-cap (domain/find only; verify doesn't count toward the cap)
Departments: executive, it, finance, management, sales, legal, support, hr, marketing, communication, ...
"""
from __future__ import annotations

import argparse

import requests

import common as C

BASE = "https://api.hunter.io/v2"
SERVICE = "hunter"


def call(path: str, params: dict) -> dict:
    key = C.get_api_key(SERVICE)
    r = requests.get(f"{BASE}/{path}", params={**params, "api_key": key}, timeout=60)
    if r.status_code >= 400:
        raise RuntimeError(f"Hunter error {r.status_code}: {r.text.replace(key, '<key>')[:300]}")
    return r.json().get("data") or {}


def slim_person(e: dict) -> dict:
    v = e.get("verification") or {}
    return {
        "name": " ".join(x for x in (e.get("first_name"), e.get("last_name")) if x),
        "position": e.get("position"),
        "department": e.get("department"),
        "email": e.get("value") or e.get("email"),
        "type": e.get("type"),
        "confidence": e.get("confidence") or e.get("score"),
        "verification": v.get("status"),
        "company": e.get("company"),
        "domain": e.get("domain"),
        "linkedin": e.get("linkedin") or e.get("linkedin_url"),
        "sources": [s.get("uri") for s in (e.get("sources") or [])][:5],
    }


def cached_call(company: str, date: str, key: str, path: str, params: dict, shape,
                dry_run: bool = False, over_cap: bool = False, counts_toward_cap: bool = True) -> dict:
    """Returns {"cached": bool, "result": ...} or {"status": "cap_reached"/"dry_run", ...}."""
    cached = C.cache_get(SERVICE, key)
    if cached is not None:
        C.ledger_append(SERVICE, {"timestamp": C.now_iso(), "service": SERVICE, "company": company,
                                  "date": date, "lookup_key": key, "status": "cache_hit"})
        return {"cached": True, "result": cached}
    if counts_toward_cap and C.cap_reached(SERVICE, company, date) and not over_cap:
        return {"status": "cap_reached", "result": None}
    if dry_run:
        return {"status": "dry_run", "path": path, "params": params, "lookup_key": key, "result": None}
    C.ledger_append(SERVICE, {"timestamp": C.now_iso(), "service": SERVICE, "company": company, "date": date,
                              "lookup_key": key, "input": str(params),
                              "status": "attempt" if counts_toward_cap else "verify_attempt"})
    result = shape(call(path, params))
    C.cache_put(SERVICE, key, result)
    return {"cached": False, "result": result}


def api_find(company: str, date: str, domain: str, name: str, dry_run=False, over_cap=False) -> dict:
    key = f"find:{C.norm(name)}@{domain.lower()}"
    return cached_call(company, date, key, "email-finder", {"domain": domain, "full_name": name},
                       slim_person, dry_run, over_cap)


def api_verify(email: str, company: str = "", date: str = "", dry_run=False) -> dict:
    email = email.strip().lower()
    key = f"verify:{email}"
    return cached_call(company, date, key, "email-verifier", {"email": email},
                       lambda d: {"email": d.get("email", email), "status": d.get("status"),
                                  "result": d.get("result"), "score": d.get("score")},
                       dry_run, counts_toward_cap=False)


def api_domain(company: str, date: str, domain: str, department=None, limit=10, dry_run=False, over_cap=False):
    params = {"domain": domain, "limit": limit, "type": "personal"}
    if department:
        params["department"] = department
    key = f"domain:{domain.lower()}:{department or 'all'}:{limit}"
    return cached_call(company, date, key, "domain-search", params,
                       lambda d: {"pattern": d.get("pattern"), "organization": d.get("organization"),
                                  "people": [slim_person(e) for e in d.get("emails") or []]},
                       dry_run, over_cap)


def _print_or_exit(out: dict):
    if out.get("status") == "cap_reached":
        raise SystemExit(C.json.dumps({"status": "cap_reached", "service": SERVICE,
                                       "hint": "Needs --user-approved-over-cap, only when the user named extra people."}))
    C.print_json(out)


def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    for name in ("domain", "find", "verify"):
        s = sub.add_parser(name)
        s.add_argument("--company", required=True)
        s.add_argument("--date", required=True)
        s.add_argument("--dry-run", action="store_true")
        s.add_argument("--user-approved-over-cap", action="store_true")
        if name == "domain":
            s.add_argument("--domain", required=True)
            s.add_argument("--department")
            s.add_argument("--limit", type=int, default=10)
        elif name == "find":
            s.add_argument("--domain", required=True)
            s.add_argument("--name", required=True)
        else:
            s.add_argument("--email", required=True)
    sub.add_parser("account")
    a = p.parse_args()

    if a.cmd == "account":
        C.print_json(call("account", {}))
    elif a.cmd == "domain":
        _print_or_exit(api_domain(a.company, a.date, a.domain, a.department, a.limit, a.dry_run,
                                  a.user_approved_over_cap))
    elif a.cmd == "find":
        _print_or_exit(api_find(a.company, a.date, a.domain, a.name, a.dry_run, a.user_approved_over_cap))
    else:
        _print_or_exit(api_verify(a.email, a.company, a.date, a.dry_run))


if __name__ == "__main__":
    main()
