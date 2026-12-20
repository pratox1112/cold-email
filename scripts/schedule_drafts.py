"""Schedule, list, cancel and verify Gmail drafts. Python never sends: it only adds a
'sched/YYYY-MM-DD_HHMM' label that the Apps Script scheduler acts on.

Usage:
  schedule_drafts.py --at "2026-12-19 09:00" --company "Acme" [--stagger 3]
  schedule_drafts.py --at "2026-12-19 09:00" --draft-ids r123 r456
  schedule_drafts.py --list
  schedule_drafts.py --cancel --company "Acme"        (removes the label; draft stays)
  schedule_drafts.py --verify                         (checks Sent, writes data/sent_log.csv)
Times are in the timezone from config.json, which must match the Apps Script project.
"""
from __future__ import annotations

import argparse
import csv
import sys
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from googleapiclient.errors import HttpError

from common import DATA, load_config, norm, now_iso, print_json
from gmail_auth import get_or_create_label, get_service

CONTACTS = DATA / "contacts.csv"
SENT_LOG = DATA / "sent_log.csv"
PREFIX = "sched/"


def read_contacts() -> list[dict]:
    if not CONTACTS.exists():
        return []
    with CONTACTS.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def write_contacts(rows: list[dict]) -> None:
    if not rows:
        return
    with CONTACTS.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


def sched_labels(svc) -> dict[str, str]:
    """label id -> name, for sched/ labels"""
    labels = svc.users().labels().list(userId="me").execute().get("labels", [])
    return {l["id"]: l["name"] for l in labels if l["name"].startswith(PREFIX)}


def get_draft(svc, draft_id: str):
    try:
        return svc.users().drafts().get(userId="me", id=draft_id, format="metadata").execute()
    except HttpError as e:
        if e.resp.status == 404:
            return None
        raise


def header(draft: dict, name: str) -> str:
    for h in draft["message"]["payload"].get("headers", []):
        if h["name"].lower() == name.lower():
            return h["value"]
    return ""


def select_rows(rows, a) -> list[dict]:
    if a.draft_ids:
        return [r for r in rows if r["draft_id"] in a.draft_ids]
    if a.company:
        return [r for r in rows if norm(r["company"]) == norm(a.company) and r["status"] in ("draft", "scheduled")]
    sys.exit("Choose drafts with --company or --draft-ids")


def cmd_schedule(svc, cfg, a):
    tz = ZoneInfo(cfg["timezone"])
    start = datetime.strptime(a.at, "%Y-%m-%d %H:%M").replace(tzinfo=tz)
    if start <= datetime.now(tz) + timedelta(minutes=5):
        sys.exit("Send time must be at least 5 minutes in the future.")
    rows = read_contacts()
    chosen = select_rows(rows, a)
    if a.draft_ids:
        missing = set(a.draft_ids) - {r["draft_id"] for r in chosen}
        if missing:
            sys.exit(f"Draft ids not in data/contacts.csv: {sorted(missing)}")
    if not chosen:
        sys.exit("No matching drafts.")

    existing = sched_labels(svc)
    out = []
    for n, r in enumerate(chosen):
        draft = get_draft(svc, r["draft_id"])
        if draft is None:
            out.append({"draft_id": r["draft_id"], "to": r["to"], "status": "skipped_draft_gone"})
            continue
        to = header(draft, "To")
        if not to:
            out.append({"draft_id": r["draft_id"], "status": "skipped_empty_to"})
            continue
        when = start + timedelta(minutes=a.stagger * n)
        name = f"{PREFIX}{when:%Y-%m-%d_%H%M}"
        label_id = get_or_create_label(svc, name)
        body = {"addLabelIds": [label_id], "removeLabelIds": [i for i in existing if i != label_id]}
        svc.users().threads().modify(userId="me", id=draft["message"]["threadId"], body=body).execute()
        r["scheduled_for"] = f"{when:%Y-%m-%d %H:%M}"
        r["status"] = "scheduled"
        out.append({"draft_id": r["draft_id"], "to": to, "send_at": r["scheduled_for"], "label": name})
    write_contacts(rows)
    print_json(out)


def cmd_cancel(svc, cfg, a):
    rows = read_contacts()
    existing = sched_labels(svc)
    out = []
    for r in select_rows(rows, a):
        draft = get_draft(svc, r["draft_id"])
        if draft is None:
            out.append({"draft_id": r["draft_id"], "status": "draft_gone (maybe already sent)"})
            continue
        svc.users().threads().modify(
            userId="me", id=draft["message"]["threadId"], body={"removeLabelIds": list(existing)}
        ).execute()
        r["scheduled_for"], r["status"] = "", "draft"
        out.append({"draft_id": r["draft_id"], "to": r["to"], "status": "cancelled"})
    write_contacts(rows)
    print_json(out)


def cmd_list(svc, cfg, a):
    out = []
    for label_id, name in sorted(sched_labels(svc).items(), key=lambda x: x[1]):
        threads = svc.users().threads().list(userId="me", labelIds=[label_id]).execute().get("threads", [])
        for t in threads:
            th = svc.users().threads().get(userId="me", id=t["id"], format="metadata",
                                           metadataHeaders=["To", "Subject"]).execute()
            m = th["messages"][-1]
            h = {x["name"]: x["value"] for x in m["payload"]["headers"]}
            out.append({"send_at": name[len(PREFIX):], "to": h.get("To", ""), "subject": h.get("Subject", ""),
                        "is_draft": "DRAFT" in m.get("labelIds", [])})
    print_json(out)


def cmd_verify(svc, cfg, a):
    tz = ZoneInfo(cfg["timezone"])
    rows = read_contacts()
    log = []
    for r in rows:
        if r["status"] != "scheduled" or not r["scheduled_for"]:
            continue
        due = datetime.strptime(r["scheduled_for"], "%Y-%m-%d %H:%M").replace(tzinfo=tz)
        if due > datetime.now(tz):
            continue
        th = svc.users().threads().get(userId="me", id=r["thread_id"], format="minimal").execute()
        sent = [m for m in th.get("messages", []) if "SENT" in m.get("labelIds", [])]
        still_draft = get_draft(svc, r["draft_id"]) is not None
        if sent:
            ts = datetime.fromtimestamp(int(sent[-1]["internalDate"]) / 1000, tz)
            r["status"] = "sent"
            log.append({"checked": now_iso(), "draft_id": r["draft_id"], "thread_id": r["thread_id"],
                        "to": r["to"], "company": r["company"], "role": r["role"],
                        "scheduled_for": r["scheduled_for"], "sent_at": f"{ts:%Y-%m-%d %H:%M}",
                        "minutes_late": round((ts - due).total_seconds() / 60, 1)})
        elif still_draft:
            log.append({"draft_id": r["draft_id"], "to": r["to"], "scheduled_for": r["scheduled_for"],
                        "sent_at": "NOT SENT (still a draft, check the scheduler log)"})
    write_contacts(rows)
    sent_rows = [l for l in log if "thread_id" in l]
    if sent_rows:
        new = not SENT_LOG.exists()
        with SENT_LOG.open("a", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(sent_rows[0].keys()))
            if new:
                w.writeheader()
            w.writerows(sent_rows)
    print_json(log)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--at", help='"YYYY-MM-DD HH:MM" in config timezone')
    p.add_argument("--company")
    p.add_argument("--draft-ids", nargs="+")
    p.add_argument("--stagger", type=int, default=0, help="Minutes between consecutive sends")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--list", action="store_true")
    g.add_argument("--cancel", action="store_true")
    g.add_argument("--verify", action="store_true")
    a = p.parse_args()
    cfg, svc = load_config(), get_service()
    if a.list:
        cmd_list(svc, cfg, a)
    elif a.cancel:
        cmd_cancel(svc, cfg, a)
    elif a.verify:
        cmd_verify(svc, cfg, a)
    elif a.at:
        cmd_schedule(svc, cfg, a)
    else:
        p.error("give --at, --list, --cancel or --verify")


if __name__ == "__main__":
    main()
