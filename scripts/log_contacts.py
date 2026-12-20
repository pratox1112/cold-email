"""Experiment log: one row per candidate per role in data/experiments.csv, so the people-finding methods can be
compared on real results (setup file, section 4).

Usage:
  log_contacts.py "roles/<Date>/<Company - Title>" [--minutes N]   add or refresh this role's rows
  log_contacts.py --summary                                         totals by method and employer type
  log_contacts.py --set "Jane Doe" --company "Acme" replied=Y reply_quality=positive
                                                                    fill in outcome columns by hand

It reads whatever the role folder has: role.json, codex_contacts.json (every candidate Codex named),
email_plan.json and drafts.json (the people picked). It adds the email result from data/email_lookups.csv, the
draft from data/contacts.csv and the send time from data/sent_log.csv. Running it again updates rows in place and
never clears a value that was filled in before (replied, bounced, reply_quality, minutes_spent, notes).
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

import common as C

FIELDS = [
    "date", "company", "role", "req_id", "role_url", "ats", "employer_type", "track",
    "candidate", "title", "contact_type", "found_by", "method", "link_to_role", "picked",
    "employment_confirmed", "email_found", "email", "email_source", "verify_status", "cost_credits",
    "minutes_spent", "draft_id", "status", "scheduled_for", "sent_at", "replied", "bounced", "reply_quality",
    "notes", "logged_at",
]
MANUAL = {"replied", "bounced", "reply_quality", "notes"}


def exp_path() -> Path:
    return C.DATA / "experiments.csv"


def read_csv(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def name_key(name: str | None) -> str:
    """First and last name only, so 'Jane Q. Doe' and 'Jane Doe' match."""
    parts = [w for w in C.norm((name or "").replace(".", " ")).split() if len(w) > 1]
    return f"{parts[0]} {parts[-1]}" if len(parts) > 1 else " ".join(parts)


def row_key(r: dict) -> tuple:
    return C.norm(r.get("company")), C.norm(r.get("role")), name_key(r.get("candidate"))


def codex_contacts(data) -> list[dict]:
    if not data:
        return []
    if isinstance(data, list):
        return data
    if "jobs" in data:
        return [c for j in data["jobs"] for c in j.get("contacts", [])]
    return data.get("contacts", [])


def full_name(d: dict) -> str:
    return d.get("name") or " ".join(x for x in (d.get("first_name"), d.get("last_name")) if x)


def build_rows(folder: Path, minutes: float | None = None) -> list[dict]:
    role = read_json(folder / "role.json") or {}
    drafts = read_json(folder / "drafts.json") or {}
    plan = read_json(folder / "email_plan.json") or {}
    codex = codex_contacts(read_json(folder / "codex_contacts.json"))

    company = role.get("company") or drafts.get("company") or folder.name.split(" - ")[0]
    title = role.get("title") or drafts.get("role") or folder.name.split(" - ", 1)[-1]
    date = role.get("date") or drafts.get("date") or folder.parent.name
    base = {
        "date": date, "company": company, "role": title, "req_id": role.get("req_id") or drafts.get("req_id") or "",
        "role_url": role.get("job_link") or drafts.get("apply_link") or "", "ats": role.get("ats") or "",
        "track": role.get("track") or drafts.get("resume_track") or "",
        "minutes_spent": "" if minutes is None else minutes,
    }

    lookups, spent = {}, defaultdict(float)
    for r in read_csv(C.DATA / "email_lookups.csv"):  # later rows win; credits add up across all of them
        if C.norm(r.get("company")) == C.norm(company):
            k = name_key(r.get("name"))
            lookups[k] = r
            try:
                spent[k] += float(r.get("credits_spent") or 0)
            except ValueError:
                pass
    role_type = role.get("employer_type") or next(
        (r.get("employer_type") for r in lookups.values() if r.get("employer_type")), "")
    drafted = {}
    for r in read_csv(C.DATA / "contacts.csv"):
        if C.norm(r.get("company")) == C.norm(company) and C.norm(r.get("role")) == C.norm(title):
            drafted[name_key(f"{r.get('first_name', '')} {r.get('last_name', '')}")] = r
    sent = {r["draft_id"]: r.get("sent_at", "") for r in read_csv(C.DATA / "sent_log.csv") if r.get("draft_id")}

    picked: dict[str, dict] = {}
    for c in plan.get("contacts", []):
        picked[name_key(full_name(c))] = c
    for d in drafts.get("drafts", []):
        picked[name_key(full_name(d))] = {**picked.get(name_key(full_name(d)), {}), **d}
    codex_by = {name_key(c.get("name")): c for c in codex if c.get("name")}

    rows = []
    for key in list(dict.fromkeys(list(picked) + list(codex_by))):
        p, cx = picked.get(key), codex_by.get(key, {})
        src = p or cx
        method = (p or {}).get("method") or ("codex" if cx else "")
        lk = lookups.get(key, {})
        dr = drafted.get(key, {})
        email = (p or {}).get("to") or lk.get("email") or ""
        rows.append({
            **base,
            "employer_type": lk.get("employer_type") or role_type,
            "candidate": full_name(src),
            "title": src.get("title") or cx.get("title") or "",
            # drafts.json's contact_type is the ask used (recruiter/manager); the person's own type comes first
            "contact_type": (src.get("plan_contact_type") or cx.get("contact_type") or src.get("contact_type")
                             or ""),
            "found_by": "codex" if cx else (method.split("+")[0] if method else ""),
            "method": method,
            "link_to_role": cx.get("link_to_role") or "",
            "picked": "Y" if p else "N",
            "employment_confirmed": lk.get("employment_confirmed", ""),
            "email_found": "Y" if email else ("N" if lk else ""),
            "email": email,
            "email_source": (p or {}).get("email_source") or lk.get("outcome") or "",
            "verify_status": lk.get("verify_status", ""),
            "cost_credits": round(spent[key], 2) if lk else "",
            "draft_id": dr.get("draft_id", ""),
            "status": dr.get("status", ""),
            "scheduled_for": dr.get("scheduled_for", ""),
            "sent_at": sent.get(dr.get("draft_id", ""), ""),
            "logged_at": C.now_iso(),
        })
    return rows


def merge(existing: list[dict], new: list[dict]) -> list[dict]:
    """New values win when they aren't blank; blanks never clear what was there."""
    by = {row_key(r): r for r in existing}
    order = [row_key(r) for r in existing]
    for r in new:
        k = row_key(r)
        if k in by:
            old = by[k]
            by[k] = {f: (r.get(f) if str(r.get(f, "")).strip() and f not in MANUAL else old.get(f, ""))
                     for f in FIELDS}
            for f in MANUAL:  # manual columns: only fill when empty
                if not str(by[k].get(f, "")).strip():
                    by[k][f] = r.get(f, "")
        else:
            by[k] = {f: r.get(f, "") for f in FIELDS}
            order.append(k)
    return [by[k] for k in order]


def write(rows: list[dict]) -> None:
    C.DATA.mkdir(parents=True, exist_ok=True)
    with exp_path().open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows({k: r.get(k, "") for k in FIELDS} for r in rows)


def log_role(folder: Path, minutes: float | None = None) -> list[dict]:
    if not folder.is_dir():
        sys.exit(f"No role folder at {folder}")
    rows = build_rows(folder, minutes)
    write(merge(read_csv(exp_path()), rows))
    return rows


def set_values(candidate: str, company: str, values: list[str]) -> dict:
    rows = read_csv(exp_path())
    hits = [r for r in rows if C.norm(r["candidate"]) == C.norm(candidate) and C.norm(r["company"]) == C.norm(company)]
    if len(hits) != 1:
        sys.exit(f"{len(hits)} rows match {candidate} at {company}; need exactly one")
    for v in values:
        k, _, val = v.partition("=")
        if k not in FIELDS:
            sys.exit(f"Unknown column {k}")
        hits[0][k] = val
    write(rows)
    return hits[0]


def summary(rows: list[dict]) -> dict:
    def tally(group_by: str) -> dict:
        t = defaultdict(lambda: {"candidates": 0, "picked": 0, "email_found": 0, "sent": 0, "replied": 0,
                                 "credits": 0.0})
        for r in rows:
            g = t[r.get(group_by) or "(blank)"]
            g["candidates"] += 1
            g["picked"] += r.get("picked") == "Y"
            g["email_found"] += r.get("email_found") == "Y"
            g["sent"] += bool(r.get("sent_at"))
            g["replied"] += r.get("replied", "").upper() == "Y"
            try:
                g["credits"] = round(g["credits"] + float(r.get("cost_credits") or 0), 2)
            except ValueError:
                pass
        return dict(t)

    return {"roles": len({(C.norm(r["company"]), C.norm(r["role"])) for r in rows}), "rows": len(rows),
            "by_method": tally("method"), "by_found_by": tally("found_by"),
            "by_employer_type": tally("employer_type"), "by_contact_type": tally("contact_type")}


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("folder", nargs="?")
    p.add_argument("--minutes", type=float, help="minutes spent on this role's people search")
    p.add_argument("--summary", action="store_true")
    p.add_argument("--set", metavar="CANDIDATE")
    p.add_argument("--company")
    p.add_argument("values", nargs="*", help="column=value pairs for --set")
    a = p.parse_args(argv)
    if a.summary:
        C.print_json(summary(read_csv(exp_path())))
    elif a.set:
        if not a.company:
            p.error("--set needs --company")
        vals = ([a.folder] if a.folder else []) + a.values
        C.print_json(set_values(a.set, a.company, vals))
    elif a.folder:
        folder = Path(a.folder)
        folder = folder if folder.is_absolute() else C.ROOT / folder
        rows = log_role(folder, a.minutes)
        C.print_json({"logged": len(rows), "picked": sum(r["picked"] == "Y" for r in rows),
                      "email_found": sum(r["email_found"] == "Y" for r in rows), "file": str(exp_path())})
    else:
        p.error("give a role folder, --summary or --set")


if __name__ == "__main__":
    main()
