"""log_contacts.py: experiment rows built from a role folder and the data logs (no network)."""
import csv
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import common as C  # noqa: E402
import log_contacts as lc  # noqa: E402


def write_csv(path: Path, rows: list[dict]):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


@pytest.fixture
def role(tmp_path, monkeypatch):
    monkeypatch.setattr(C, "DATA", tmp_path / "data")
    folder = tmp_path / "roles" / "Dec 20th" / "Acme - ML Engineer"
    folder.mkdir(parents=True)
    (folder / "role.json").write_text(json.dumps({
        "company": "Acme", "title": "ML Engineer", "date": "Dec 20th", "req_id": "R1", "ats": "ashby",
        "job_link": "https://jobs.example/acme/1", "track": "MLE"}), encoding="utf-8")
    (folder / "codex_contacts.json").write_text(json.dumps({"contacts": [
        {"name": "Jane Doe", "title": "Head of ML", "contact_type": "hiring_manager", "link_to_role": "direct"},
        {"name": "Bob Roe", "title": "Engineer", "contact_type": "team_member", "link_to_role": "team"},
    ]}), encoding="utf-8")
    (folder / "drafts.json").write_text(json.dumps({"company": "Acme", "role": "ML Engineer", "drafts": [
        {"to": "jane@acme.com", "first_name": "Jane", "last_name": "Doe", "title": "Head of ML",
         "contact_type": "manager", "method": "codex+apollo", "email_source": "apollo"},
        {"to": "sam@acme.com", "first_name": "Sam", "last_name": "Poe", "title": "Recruiter",
         "contact_type": "recruiter", "method": "ats_page", "email_source": "published"},
    ]}), encoding="utf-8")
    write_csv(C.DATA / "email_lookups.csv", [
        {"company": "Acme", "name": "Jane Doe", "employer_type": "large_startup", "email": "jane@acme.com",
         "outcome": "apollo", "verify_status": "valid", "credits_spent": "1.0", "employment_confirmed": "Y"},
    ])
    write_csv(C.DATA / "contacts.csv", [
        {"company": "Acme", "role": "ML Engineer", "first_name": "Jane", "last_name": "Doe", "draft_id": "r-1",
         "status": "scheduled", "scheduled_for": "2026-12-22 08:00"},
    ])
    write_csv(C.DATA / "sent_log.csv", [{"draft_id": "r-1", "sent_at": "2026-12-22 08:01"}])
    return folder


def read_rows():
    return lc.read_csv(lc.exp_path())


def test_rows_for_picked_and_unpicked(role):
    lc.log_role(role, minutes=12)
    rows = {r["candidate"]: r for r in read_rows()}
    assert set(rows) == {"Jane Doe", "Sam Poe", "Bob Roe"}
    j = rows["Jane Doe"]
    assert j["picked"] == "Y" and j["found_by"] == "codex" and j["method"] == "codex+apollo"
    assert j["email_found"] == "Y" and j["verify_status"] == "valid" and j["cost_credits"] == "1.0"
    assert j["employment_confirmed"] == "Y" and j["employer_type"] == "large_startup"
    assert j["draft_id"] == "r-1" and j["sent_at"] == "2026-12-22 08:01" and j["track"] == "MLE"
    assert rows["Bob Roe"]["picked"] == "N" and rows["Bob Roe"]["email_found"] == ""
    assert rows["Sam Poe"]["found_by"] == "ats_page" and rows["Sam Poe"]["minutes_spent"] == "12"


def test_rerun_updates_without_duplicates_or_clearing(role):
    lc.log_role(role, minutes=12)
    lc.set_values("Jane Doe", "Acme", ["replied=Y", "reply_quality=positive"])
    lc.log_role(role)  # no minutes this time
    rows = read_rows()
    assert len(rows) == 3
    j = next(r for r in rows if r["candidate"] == "Jane Doe")
    assert j["replied"] == "Y" and j["reply_quality"] == "positive" and j["minutes_spent"] == "12"


def test_set_rejects_unknown_column(role):
    lc.log_role(role)
    with pytest.raises(SystemExit):
        lc.set_values("Jane Doe", "Acme", ["bogus=1"])


def test_summary_counts(role):
    lc.log_role(role)
    s = lc.summary(read_rows())
    assert s["roles"] == 1 and s["rows"] == 3
    assert s["by_found_by"]["codex"] == {"candidates": 2, "picked": 1, "email_found": 1, "sent": 1,
                                         "replied": 0, "credits": 1.0}


def test_folder_without_role_json_uses_drafts(role):
    (role / "role.json").unlink()
    lc.log_role(role)
    j = next(r for r in read_rows() if r["candidate"] == "Jane Doe")
    assert j["company"] == "Acme" and j["role"] == "ML Engineer" and j["date"] == "Dec 20th"


def test_middle_initial_does_not_duplicate(role):
    data = json.loads((role / "codex_contacts.json").read_text(encoding="utf-8"))
    data["contacts"][0]["name"] = "Jane Q. Doe"
    (role / "codex_contacts.json").write_text(json.dumps(data), encoding="utf-8")
    lc.log_role(role)
    assert sum("Doe" in r["candidate"] and "Jane" in r["candidate"] for r in read_rows()) == 1
