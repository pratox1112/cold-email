"""MillionVerifier email verification with guardrails (ledger before each call, cache, credit check).

Usage:
  millionverifier_verify.py --email x@y.com --company "X" --date "Dec 20th" [--dry-run]
  millionverifier_verify.py --credits          (free call, uses no credits)

MillionVerifier's results (ok, catch_all, unknown, invalid, disposable, unverified, error) are mapped to the
same words ZeroBounce uses, so find_email.py treats both verifiers alike:
  ok -> valid, catch_all/catch-all -> catch-all, invalid/disposable -> invalid, anything else -> unknown.
"""
from __future__ import annotations

import argparse

import requests

import common as C

BASE = "https://api.millionverifier.com/api/v3"
SERVICE = "millionverifier"

STATUS_MAP = {
    "ok": "valid",
    "catch_all": "catch-all",
    "catch-all": "catch-all",
    "invalid": "invalid",
    "disposable": "invalid",
}


def map_status(result: str | None) -> str:
    return STATUS_MAP.get((result or "").strip().lower(), "unknown")


def _get(url: str, params: dict, timeout: int = 60) -> dict:
    key = C.get_api_key(SERVICE)
    r = requests.get(url, params={**params, "api": key}, timeout=timeout)
    text = r.text.replace(key, "<key>")
    if r.status_code >= 400:
        raise RuntimeError(f"MillionVerifier error {r.status_code}: {text[:200]}")
    data = r.json()
    if isinstance(data, dict) and data.get("error"):
        raise RuntimeError(f"MillionVerifier error: {str(data['error']).replace(key, '<key>')[:200]}")
    return data


def credits() -> int:
    """Remaining verification credits (free call)."""
    return int(float(_get(f"{BASE}/credits", {}, timeout=30).get("credits", 0)))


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
    d = _get(f"{BASE}/", {"email": email, "timeout": 20})
    result = {
        "email": d.get("email", email),
        "status": map_status(d.get("result")),
        "raw_result": d.get("result"),
        "sub_status": d.get("subresult"),
        "quality": d.get("quality"),
        "free_email": d.get("free"),
        "role_account": d.get("role"),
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
