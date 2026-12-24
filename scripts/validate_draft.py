"""Validate an outreach email before it is saved as a draft.

Used by make_draft.py. Can also run alone on a drafts file:
    .venv\\Scripts\\python.exe scripts\\validate_draft.py roles\\<date>\\<Company - Role>\\drafts.json
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

OPENING = (
    "Hope you are doing well! I saw the {role} opening at {company} and wanted to reach out "
    "because it aligns with my experience and what I'm looking for next."
)
ASK_RECRUITER = (
    "I've attached my resume for you to look at. Would you be open to a quick chat about the "
    "opportunity? Thanks for your time. Have a great day!"
)
ASK_MANAGER = (
    "I've attached my resume for you to look at. Would you be open to a quick chat about your "
    "team and the role? Thanks for your time. Have a great day!"
)
BANNED = [
    "leverage", "passionate", "uniquely positioned", "i'd welcome the opportunity",
    "is the work i enjoy most", "i saw your post",
]
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$")


def _straight(s: str) -> str:
    return s.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')


def subject_for(role: str, company: str) -> str:
    return f"{role} role at {company}"


def validate(d: dict, role: str, company: str, cfg: dict, attachment: Path | None,
             subject: str | None = None) -> tuple[list, list]:
    """subject: a per-role override (e.g. the subject an employer asks applicants to use)."""
    errors, warnings = [], []
    body = _straight(d.get("body", "")).replace("\r\n", "\n").strip()
    first = d.get("first_name", "").strip()
    to = d.get("to", "").strip()
    ctype = d.get("contact_type", "recruiter")

    if "—" in body or "–" in body:
        errors.append("contains an em or en dash")
    if not first:
        errors.append("first_name missing")
    elif not body.startswith(f"Hi {first},"):
        errors.append(f"greeting must be 'Hi {first},'")
    if _straight(OPENING.format(role=role, company=company)) not in body:
        errors.append("fixed opening line missing or altered (check exact role title and company)")
    ask = ASK_MANAGER if ctype == "manager" else ASK_RECRUITER
    if _straight(ask) not in body:
        errors.append(f"fixed ask line for a {ctype} missing or altered")

    sig = f"Best,\n{cfg['first_name']}\n{cfg['gmail']}"
    if not body.endswith(sig):
        errors.append("signature must end the email: 'Best,' / first name / email")
    before_sig = body[: body.rfind("Best,")] if "Best," in body else body
    words = len(before_sig.split())
    lo, hi = cfg.get("word_count_min", 100), cfg.get("word_count_max", 190)
    if not lo <= words <= hi:
        errors.append(f"word count {words} outside {lo}-{hi}")

    if "\n\n" not in body:
        errors.append("blocks must be separated by blank lines")
    low = body.lower()
    for phrase in BANNED:
        if phrase in low:
            errors.append(f"banned phrase: '{phrase}'")
    if re.search(r"\d+\s*%|\d+\+", before_sig):
        errors.append("numbers or percentages in the body (leave metrics to the resume)")
    elif re.search(r"\d", before_sig.replace(role, "")):
        warnings.append("body contains digits; make sure they aren't metrics")

    if to and not EMAIL_RE.match(to):
        errors.append(f"'to' is not a valid address: {to}")
    if not to:
        warnings.append("To is empty (no verified email)")
    if attachment is None or not attachment.exists():
        errors.append(f"attachment not found: {attachment}")
    expected = subject or subject_for(role, company)
    if d.get("subject") and d["subject"] != expected:
        errors.append(f"subject must be exactly '{expected}'")
    if "—" in expected or "–" in expected:
        errors.append("subject contains an em or en dash")
    return errors, warnings


def load_spec(path: Path) -> dict:
    spec = json.loads(path.read_text(encoding="utf-8"))
    for k in ("company", "role", "resume_track", "drafts"):
        if k not in spec:
            sys.exit(f"{path}: missing '{k}'")
    return spec


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).parent))
    from common import ROOT, load_config

    cfg = load_config()
    spec = load_spec(Path(sys.argv[1]))
    att = ROOT / cfg["resume_tracks"].get(spec["resume_track"], "")
    bad = 0
    for i, d in enumerate(spec["drafts"]):
        errs, warns = validate(d, spec["role"], spec["company"], cfg, att, spec.get("subject"))
        status = "FAIL" if errs else "OK"
        bad += bool(errs)
        print(f"[{i}] {d.get('first_name', '?')} <{d.get('to', '')}>: {status}")
        for e in errs:
            print(f"     error: {e}")
        for w in warns:
            print(f"     warning: {w}")
    sys.exit(1 if bad else 0)
