"""Shared helpers: paths, config, secrets, ledgers, caches and per-company caps."""
from __future__ import annotations

import csv
import json
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
CACHE = DATA / "cache"
SECRETS_DIR = Path.home() / ".cold-email"
CREDENTIALS_FILE = SECRETS_DIR / "credentials.json"
TOKEN_FILE = SECRETS_DIR / "token.json"

KEYRING_USER = "default"
KEY_SERVICES = {
    "wiza": "wiza-api-key",
    "hunter": "hunter-api-key",
    "apollo": "apollo-api-key",
    "zerobounce": "zerobounce-api-key",
    "millionverifier": "millionverifier-api-key",
}


def load_config() -> dict:
    path = ROOT / "config.json"
    if not path.exists():
        sys.exit(f"Missing {path}. Copy config.example.json to config.json and fill it in.")
    return json.loads(path.read_text(encoding="utf-8"))


def get_api_key(service: str) -> str:
    import keyring

    key = keyring.get_password(KEY_SERVICES[service], KEYRING_USER)
    if not key:
        sys.exit(
            f"No {service} API key in Windows Credential Manager. "
            f"Run: .venv\\Scripts\\python.exe scripts\\set_key.py {service}"
        )
    return key


def norm(s: str | None) -> str:
    return " ".join((s or "").lower().split())


# ---------- ledger: every paid/limited API attempt is written BEFORE the call ----------

LEDGER_FIELDS = ["timestamp", "service", "company", "date", "lookup_key", "input", "status", "result_summary"]


def ledger_path(service: str) -> Path:
    return DATA / f"{service}_ledger.csv"


def ledger_append(service: str, row: dict) -> None:
    path = ledger_path(service)
    DATA.mkdir(parents=True, exist_ok=True)
    new = not path.exists()
    with path.open("a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=LEDGER_FIELDS)
        if new:
            w.writeheader()
        w.writerow({k: row.get(k, "") for k in LEDGER_FIELDS})


def ledger_count(service: str, company: str, date: str) -> int:
    """Lookup attempts recorded for this company on this application date.

    Only rows with status 'attempt' count: cache hits, results and verifications don't.
    """
    path = ledger_path(service)
    if not path.exists():
        return 0
    with path.open(newline="", encoding="utf-8") as f:
        return sum(
            1
            for r in csv.DictReader(f)
            if norm(r["company"]) == norm(company)
            and norm(r["date"]) == norm(date)
            and r["status"] == "attempt"
        )


def cap_reached(service: str, company: str, date: str) -> bool:
    cap = load_config().get("caps_per_company_per_date", {}).get(service, 3)
    return ledger_count(service, company, date) >= cap


PERSONAL_DOMAINS = {
    "gmail.com", "googlemail.com", "yahoo.com", "ymail.com", "hotmail.com", "outlook.com", "live.com",
    "msn.com", "aol.com", "icloud.com", "me.com", "mac.com", "proton.me", "protonmail.com", "gmx.com",
    "gmx.de", "mail.com", "yandex.com", "zoho.com", "qq.com", "163.com", "126.com", "rediffmail.com",
}


def is_personal(email: str | None) -> bool:
    if not email or "@" not in email:
        return False
    return email.rsplit("@", 1)[1].lower().strip() in PERSONAL_DOMAINS


def check_cap(service: str, company: str, date: str, over_cap_ok: bool) -> None:
    cap = load_config().get("caps_per_company_per_date", {}).get(service, 3)
    used = ledger_count(service, company, date)
    if used >= cap and not over_cap_ok:
        sys.exit(
            json.dumps(
                {
                    "status": "cap_reached",
                    "service": service,
                    "company": company,
                    "date": date,
                    "used": used,
                    "cap": cap,
                    "hint": "Needs --user-approved-over-cap, only when the user named extra people.",
                }
            )
        )


# ---------- cache ----------

def cache_get(service: str, key: str):
    path = CACHE / f"{service}.json"
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8")).get(key)


def cache_put(service: str, key: str, value) -> None:
    CACHE.mkdir(parents=True, exist_ok=True)
    path = CACHE / f"{service}.json"
    data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    data[key] = value
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")


def now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


def print_json(obj) -> None:
    print(json.dumps(obj, indent=2, ensure_ascii=False))
