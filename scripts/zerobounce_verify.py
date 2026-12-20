"""ZeroBounce email verification with guardrails (ledger before each call, cache, credit check).

Usage:
  zerobounce_verify.py --email x@y.com --company "X" --date "Dec 20th" [--dry-run]
  zerobounce_verify.py --credits          (free call, uses no credits)
Statuses: valid, invalid, catch-all, unknown, spamtrap, abuse, do_not_mail.
"""
from __future__ import annotations

import argparse

import requests

import common as C

BASE = "https://api.zerobounce.net/v2"
SERVICE = "zerobounce"


def _get(path: str, params: dict, timeout: int = 60) -> dict:
    key = C.get_api_key(SERVICE)
    r = requests.get(f"{BASE}/{path}", params={**params, "api_key": key}, timeout=timeout)
    text = r.text.replace(key, "<key>")
    if r.status_code >= 400:
        raise RuntimeError(f"ZeroBounce error {r.status_code}: {text[:200]}")
    data = r.json()
    if isinstance(data, dict) and data.get("error"):
        raise RuntimeError(f"ZeroBounce error: {str(data['error']).replace(key, '<key>')[:200]}")
    return data


def credits() -> int:
    """Remaining credits (free call). Returns -1 if ZeroBounce reports an invalid key."""
    return int(float(_get("getcredits", {}, timeout=30).get("Credits", 0)))


def validate(email: str, company: str = "", date: str = "", dry_run: bool = False) -> dict:
    email = email.strip().lower()
    key = f"email:{email}"
    cached = C.cache_get(SERVICE, key)
    if cached is not None:
        C.ledger_append(SERVICE, {"timestamp": C.now_iso(), "service": SERVICE, "company": company,
                                  "date": date, "lookup_key": key, "status": "cache_hit"})
        return {**cached, "cached": True}
    if dry_run:
        return {"email": email, "status": "dry_run"}
    if credits() <= 0:
        return {"email": email, "status": "no_credits"}

    C.ledger_append(SERVICE, {"timestamp": C.now_iso(), "service": SERVICE, "company": company, "date": date,
                              "lookup_key": key, "input": email, "status": "verify_attempt"})
    d = _get("validate", {"email": email, "ip_address": ""})
    result = {
        "email": d.get("address", email),
        "status": d.get("status"),
        "sub_status": d.get("sub_status"),
        "free_email": d.get("free_email"),
        "mx_found": d.get("mx_found"),
    }
    C.cache_put(SERVICE, key, result)
    C.ledger_append(SERVICE, {"timestamp": C.now_iso(), "service": SERVICE, "company": company, "date": date,
                              "lookup_key": key, "status": "result", "result_summary": result["status"]})
    return {**result, "cached": False}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--email")
    p.add_argument("--company", default="")
    p.add_argument("--date", default="")
    p.add_argument("--credits", action="store_true")
    p.add_argument("--dry-run", action="store_true")
    a = p.parse_args()
    if a.credits:
        C.print_json({"credits": credits()})
    elif a.email:
        C.print_json(validate(a.email, a.company, a.date, a.dry_run))
    else:
        p.error("give --email or --credits")


if __name__ == "__main__":
    main()
