"""Assemble drafts.json for a role folder from role.json + email_plan.json. Never touches Gmail.

Usage:
  build_drafts.py "roles/<Date>/<Company - Title>" [--force]

email_plan.json (written by Claude per job, after reading the attached track's resume PDF):
{
  "core": "One paragraph of track experiences only. No numbers, no dashes.",
  "closer": "Optional last sentence of the paragraph.",
  "relocation_city": "Optional; default is the first city in role.json location.",
  "subject": "Optional; replaces '<role> role at <company>', e.g. when the posting names the subject to use.",
  "contacts": [
    {"name": "Jane Doe", "first_name": "Jane", "title": "Head of Engineering",
     "contact_type": "recruiter | hiring_manager | team_member | founder",
     "to": "jane@acme.com", "email_source": "apollo", "method": "codex+apollo",
     "why_you": "One sentence on why I'm writing to this person."}
  ]
}

Each body: "Hi <first>," / fixed opening / one paragraph (why_you, config experience_line, core,
relocation_line only for on-site or hybrid roles, closer) / the recruiter or manager ask / signature.
Writes drafts.json in make_draft.py's format, runs validate_draft on each, and prints word counts.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import common as C
from validate_draft import ASK_MANAGER, ASK_RECRUITER, OPENING, validate

CITY_ALIASES = {"nyc": "New York", "new york city": "New York", "new york, ny": "New York", "sf": "San Francisco",
                "san francisco bay area": "the Bay Area", "bay area": "the Bay Area"}


def sentence(s: str | None) -> str:
    s = (s or "").strip()
    if not s:
        return ""
    s = s[0].upper() + s[1:]
    return s if s[-1] in ".!?" else s + "."


def city_of(location: str | None) -> str | None:
    if not location:
        return None
    first = re.split(r"\s*[•|;/]\s*|\s+or\s+", location)[0].strip()
    if first.lower() in CITY_ALIASES:
        return CITY_ALIASES[first.lower()]
    city = first.split(",")[0].strip()
    return CITY_ALIASES.get(city.lower(), city) or None


def needs_relocation(role: dict) -> bool:
    mode = ((role.get("flags") or {}).get("workplace") or {}).get("mode")
    if mode is None:
        wt = (role.get("workplace_type") or "").lower().replace("-", "")
        mode = "hybrid" if "hybrid" in wt else "onsite" if "onsite" in wt else None
    return mode in ("onsite", "hybrid")


def build_body(c: dict, role: dict, plan: dict, cfg: dict) -> str:
    title, company = role["title"], role["company"]
    parts = [sentence(c.get("why_you")),
             sentence(cfg.get("experience_line")),
             (plan.get("core") or "").strip()]
    city = plan.get("relocation_city") or city_of(role.get("location"))
    reloc = cfg.get("relocation_line")
    # skip when the role is in the city I'm already based in (it appears in the line itself)
    if needs_relocation(role) and city and reloc and city.lower() not in reloc.replace("{city}", "").lower():
        parts.append(sentence(reloc.format(city=city)))
    parts.append(sentence(plan.get("closer")))
    paragraph = " ".join(p for p in parts if p)
    ask = ASK_RECRUITER if c.get("contact_type") == "recruiter" else ASK_MANAGER
    return (f"Hi {c['first_name']},\n\n{OPENING.format(role=title, company=company)}\n\n{paragraph}\n\n{ask}\n\n"
            f"Best,\n{cfg['first_name']}\n{cfg['gmail']}")


def build(folder: Path, cfg: dict) -> tuple[dict, list[dict]]:
    role = json.loads((folder / "role.json").read_text(encoding="utf-8"))
    plan = json.loads((folder / "email_plan.json").read_text(encoding="utf-8"))
    if not plan.get("core"):
        sys.exit("email_plan.json needs a 'core' paragraph")
    track = role.get("track")
    if not track:
        sys.exit("role.json has no track; the user names one of the resume_tracks in config.json")
    attachment = C.ROOT / cfg["resume_tracks"].get(track, f"resumes/{track}.pdf")
    spec = {"company": role["company"], "role": role["title"], "date": role.get("date"), "resume_track": track,
            "req_id": role.get("req_id") or role.get("job_id"), "apply_link": role.get("apply_link"), "drafts": []}
    if plan.get("subject"):  # e.g. the subject line an employer tells applicants to use
        spec["subject"] = plan["subject"].strip()
    report = []
    hi = cfg.get("word_count_max", 190)
    lo = cfg.get("word_count_min", 100)
    for c in plan.get("contacts", []):
        name = c.get("name") or c.get("first_name", "")
        first = c.get("first_name") or name.split()[0]
        last = c.get("last_name") or (name.split()[-1] if len(name.split()) > 1 else "")
        c = {**c, "first_name": first}
        d = {"to": (c.get("to") or "").strip(), "first_name": first, "last_name": last, "title": c.get("title", ""),
             "contact_type": "recruiter" if c.get("contact_type") == "recruiter" else "manager",
             "plan_contact_type": c.get("contact_type"), "method": c.get("method", ""),
             "email_source": c.get("email_source", ""), "body": build_body(c, role, plan, cfg)}
        spec["drafts"].append(d)
        errs, warns = validate(d, role["title"], role["company"], cfg, attachment, spec.get("subject"))
        words = len(d["body"][: d["body"].rfind("Best,")].split())
        report.append({"first_name": first, "to": d["to"], "words": words,
                       "words_to_cut": max(0, words - hi), "words_to_add": max(0, lo - words),
                       "errors": errs, "warnings": warns})
    return spec, report


def main(argv=None) -> dict:
    p = argparse.ArgumentParser()
    p.add_argument("folder")
    p.add_argument("--force", action="store_true", help="overwrite an existing drafts.json")
    a = p.parse_args(argv)
    folder = Path(a.folder)
    if not folder.is_absolute():
        folder = (Path.cwd() / folder) if (Path.cwd() / folder).exists() else C.ROOT / folder
    cfg = C.load_config()
    spec, report = build(folder, cfg)
    out = folder / "drafts.json"
    if out.exists() and not a.force:
        sys.exit(f"{out} exists; pass --force to overwrite")
    out.write_text(json.dumps(spec, indent=2, ensure_ascii=False), encoding="utf-8")
    result = {"drafts_json": str(out), "ok": all(not r["errors"] for r in report), "contacts": report}
    C.print_json(result)
    return result


if __name__ == "__main__":
    main()
