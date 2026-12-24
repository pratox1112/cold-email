"""Create Gmail drafts (never sends) from a drafts.json file, one at a time.

drafts.json format:
{
  "company": "Acme", "role": "Data Engineer", "date": "Dec 18th", "resume_track": "DE",
  "req_id": "R123", "apply_link": "https://...",
  "drafts": [
    {"to": "jane@acme.com", "first_name": "Jane", "last_name": "Doe", "title": "Technical Recruiter",
     "contact_type": "recruiter", "method": "A1", "email_source": "wiza", "body": "Hi Jane,\\n\\n..."}
  ]
}

Usage:
  make_draft.py <drafts.json> [--only N] [--dry-run]
  make_draft.py --test-to-self       (Phase 1: one test draft to my own Gmail)
"""
from __future__ import annotations

import argparse
import base64
import csv
import sys
from email.message import EmailMessage
from pathlib import Path

from common import DATA, ROOT, load_config, now_iso, print_json
from validate_draft import ASK_RECRUITER, OPENING, load_spec, subject_for, validate

CONTACT_FIELDS = [
    "created", "date", "company", "role", "req_id", "first_name", "last_name", "title", "to",
    "contact_type", "method", "email_source", "resume_track", "draft_id", "message_id",
    "thread_id", "scheduled_for", "status",
]


def build_mime(cfg: dict, to: str, subject: str, body: str, attachment: Path) -> EmailMessage:
    m = EmailMessage()
    if to:
        m["To"] = to
    m["From"] = cfg["gmail"]
    m["Subject"] = subject
    m.set_content(body)  # plain text; Gmail shows it in the default font
    att_name = f"{cfg['first_name']}_{cfg['last_name']}_Resume.pdf"
    m.add_attachment(attachment.read_bytes(), maintype="application", subtype="pdf", filename=att_name)
    return m


def record_contact(row: dict) -> None:
    path = DATA / "contacts.csv"
    DATA.mkdir(parents=True, exist_ok=True)
    new = not path.exists()
    with path.open("a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=CONTACT_FIELDS)
        if new:
            w.writeheader()
        w.writerow({k: row.get(k, "") for k in CONTACT_FIELDS})


def test_spec(cfg: dict) -> dict:
    role, company = "Test Data Engineer", "Example Co"
    para = (
        "I have several years of experience building data pipelines and reporting for analytics teams, "
        "and in my previous roles I designed ingestion jobs that pulled data from several sources into a "
        "cloud warehouse, wrote SQL models that business teams used every day, and set up checks that "
        "caught data quality issues before they reached dashboards. This is a test draft created by the "
        "setup script, so please check the font, the line breaks, the subject line and the attachment."
    )
    body = (
        f"Hi {cfg['first_name']},\n\n{OPENING.format(role=role, company=company)}\n\n{para}\n\n"
        f"{ASK_RECRUITER}\n\nBest,\n{cfg['first_name']}\n{cfg['gmail']}"
    )
    track = next(iter(cfg["resume_tracks"]))
    return {
        "company": company, "role": role, "date": "test", "resume_track": track,
        "drafts": [{"to": cfg["gmail"], "first_name": cfg["first_name"], "contact_type": "recruiter",
                    "method": "test", "email_source": "self", "body": body}],
    }


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("spec", nargs="?")
    p.add_argument("--only", type=int, help="Create only the draft at this index")
    p.add_argument("--dry-run", action="store_true", help="Validate and build, but don't call Gmail")
    p.add_argument("--test-to-self", action="store_true")
    a = p.parse_args()

    cfg = load_config()
    if a.test_to_self:
        spec = test_spec(cfg)
    elif a.spec:
        spec = load_spec(Path(a.spec))
    else:
        p.error("give a drafts.json path or --test-to-self")

    role, company = spec["role"], spec["company"]
    attachment = ROOT / cfg["resume_tracks"].get(spec["resume_track"], "__missing__")
    subject = spec.get("subject") or subject_for(role, company)  # per-role override from email_plan.json
    items = list(enumerate(spec["drafts"]))
    if a.only is not None:
        items = [items[a.only]]

    # Validate everything first; nothing is created if any draft fails.
    failed = False
    for i, d in items:
        errs, warns = validate(d, role, company, cfg, attachment, subject)
        for w in warns:
            print(f"[{i}] warning: {w}", file=sys.stderr)
        if errs:
            failed = True
            print(f"[{i}] {d.get('first_name')} FAILED validation:", file=sys.stderr)
            for e in errs:
                print(f"     - {e}", file=sys.stderr)
    if failed:
        sys.exit(1)

    svc = None
    if not a.dry_run:
        from gmail_auth import get_or_create_label, get_service, label_draft

        svc = get_service()
        label_id = get_or_create_label(svc, f"outreach/{company}")

    results = []
    for i, d in items:
        mime = build_mime(cfg, d.get("to", ""), subject, d["body"], attachment)
        if a.dry_run:
            results.append({"index": i, "to": d.get("to", ""), "subject": subject, "status": "dry_run_ok"})
            continue
        raw = base64.urlsafe_b64encode(mime.as_bytes()).decode()
        try:
            draft = svc.users().drafts().create(userId="me", body={"message": {"raw": raw}}).execute()
            label_draft(svc, draft, add=[label_id])
        except Exception as e:  # stop at first failure
            print_json(results)
            sys.exit(f"[{i}] Gmail error, stopping: {e}")
        record_contact({
            "created": now_iso(), "date": spec.get("date", ""), "company": company, "role": role,
            "req_id": spec.get("req_id", ""), "first_name": d.get("first_name", ""),
            "last_name": d.get("last_name", ""), "title": d.get("title", ""), "to": d.get("to", ""),
            "contact_type": d.get("contact_type", ""), "method": d.get("method", ""),
            "email_source": d.get("email_source", ""), "resume_track": spec["resume_track"],
            "draft_id": draft["id"], "message_id": draft["message"]["id"],
            "thread_id": draft["message"]["threadId"], "status": "draft",
        })
        results.append({"index": i, "to": d.get("to", ""), "draft_id": draft["id"], "status": "draft_created"})
    print_json(results)


if __name__ == "__main__":
    main()
