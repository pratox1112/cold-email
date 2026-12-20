"""Parse pasted Codex people output (docs/codex-people-prompt.md) into JSON.

Usage:
  parse_codex.py FILE            (or "-" / nothing to read stdin)
  parse_codex.py FILE --role-folder "roles/<Date>/<Company - Title>"   (also writes codex_contacts.json there)

Handles: one "### Title — Company — Location — Req" section per job, a bare table with no heading,
bold names, markdown links in any cell, empty or "—" cells, and the Team / Shortfall lines.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import common as C

LINK_RE = re.compile(r"\[([^\]]*)\]\((https?://[^)\s]+)\)")
URL_RE = re.compile(r"https?://[^\s)<>|\]]+")
EMPTY = {"", "-", "—", "–", "?",  # "?" is a dash after a PowerShell 5.1 pipe
 "n/a", "na", "none", "null", "not found", "not available", "—."}
HEADER_KEYS = [  # (field, words that identify the column header)
    ("num", ("#", "no", "no.")),
    ("name", ("full name", "name")),
    ("title", ("current title", "title")),
    ("contact_type", ("contact type", "type")),
    ("link_to_role", ("link to role", "link")),
    ("evidence", ("evidence",)),
    ("linkedin", ("linkedin",)),
    ("other_profile", ("other public profile", "other profile", "other")),
]
CONTACT_TYPES = {"hiring_manager", "team_member", "recruiter", "founder", "agency_recruiter"}


def clean(cell: str) -> str:
    s = cell.strip()
    s = re.sub(r"\*\*(.+?)\*\*|__(.+?)__", lambda m: m.group(1) or m.group(2), s)
    s = s.strip("*_` ").strip()
    return "" if s.lower() in EMPTY else s


def plain(cell: str) -> str:
    """Cell text with markdown links reduced to their label."""
    return clean(LINK_RE.sub(lambda m: m.group(1), cell))


def urls(cell: str) -> list[str]:
    found = [m.group(2) for m in LINK_RE.finditer(cell)]
    rest = LINK_RE.sub(" ", cell)
    found += [u.rstrip(".,;") for u in URL_RE.findall(rest)]
    out = []
    for u in found:
        if u not in out:
            out.append(u)
    return out


def split_row(line: str) -> list[str]:
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|"):
        s = s[:-1]
    # don't split on pipes inside markdown link labels
    cells, depth, cur = [], 0, ""
    for ch in s:
        if ch == "[":
            depth += 1
        elif ch == "]":
            depth = max(0, depth - 1)
        if ch == "|" and depth == 0:
            cells.append(cur)
            cur = ""
        else:
            cur += ch
    cells.append(cur)
    return [c.strip() for c in cells]


def map_header(cells: list[str]) -> dict[int, str]:
    mapping = {}
    for i, c in enumerate(cells):
        h = plain(c).lower() or "#"
        for field, keys in HEADER_KEYS:
            if field in mapping.values():
                continue
            if any(h == k or h.startswith(k) for k in keys) or (field == "linkedin" and "linkedin" in h):
                mapping[i] = field
                break
    return mapping


def is_separator(line: str) -> bool:
    return bool(re.fullmatch(r"\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?", line.strip()))


def norm_type(s: str) -> str | None:
    t = re.sub(r"[\s-]+", "_", s.strip().lower())
    if t in CONTACT_TYPES:
        return t
    for ct in CONTACT_TYPES:
        if ct.replace("_", "") in t.replace("_", ""):
            return ct
    if "manager" in t or "lead" in t or "head" in t:
        return "hiring_manager"
    return t or None


def contact_from(cells: list[str], header: dict[int, str]) -> dict | None:
    raw = {header[i]: cells[i] for i in header if i < len(cells)}
    name = plain(raw.get("name", ""))
    if not name:
        return None
    ev_cell = raw.get("evidence", "")
    li = urls(raw.get("linkedin", ""))
    other = urls(raw.get("other_profile", ""))
    link = plain(raw.get("link_to_role", "")).lower() or None
    return {
        "name": name,
        "title": plain(raw.get("title", "")) or None,
        "contact_type": norm_type(plain(raw.get("contact_type", ""))),
        "link_to_role": link.split()[0].strip(".,") if link else None,
        "evidence": plain(ev_cell) or None,
        "evidence_urls": urls(ev_cell),
        "linkedin": next((u for u in li if "linkedin.com" in u), li[0] if li else None),
        "other_profile": (other[0] if len(other) == 1 else other) if other else (plain(raw.get("other_profile", ""))
                                                                                 or None),
    }


def parse(text: str) -> list[dict]:
    jobs: list[dict] = []
    cur: dict | None = None
    header: dict[int, str] | None = None

    def new_job(heading: str | None) -> dict:
        sep = r"\s+[—–]\s+" if heading and re.search(r"\s[—–]\s", heading) else r"\s+-\s+"
        parts = [p.strip() for p in re.split(sep, heading)] if heading else []
        j = {"heading": heading, "title": parts[0] if parts else None, "company": parts[1] if len(parts) > 1 else None,
             "location": parts[2] if len(parts) > 2 else None, "req_id": parts[3] if len(parts) > 3 else None,
             "posting_link": None, "team": None, "shortfall": None, "contacts": []}
        jobs.append(j)
        return j

    for line in text.replace(chr(0xFEFF), "").splitlines():  # drop a byte-order mark (PowerShell pipes add one)
        s = line.strip()
        m = re.match(r"^#{2,4}\s+(.*)$", s)
        if m:
            cur, header = new_job(m.group(1).strip()), None
            continue
        m = re.match(r"^\**posting link\**\s*:\s*\**(.*)$", s, re.I)
        if m:
            cur = cur or new_job(None)
            u = urls(m.group(1))
            cur["posting_link"] = u[0] if u else (plain(m.group(1)) or None)
            continue
        m = re.match(r"^\**team\s*/\s*reports to[^:]*:\**\s*(.*)$", s, re.I)
        if m:
            cur = cur or new_job(None)
            cur["team"] = plain(m.group(1)) or None
            continue
        m = re.match(r"^\**shortfall[^:]*:\**\s*(.*)$", s, re.I)
        if m:
            cur = cur or new_job(None)
            cur["shortfall"] = plain(m.group(1)) or None
            continue
        if not s.startswith("|") and s.count("|") < 2:
            if not s:
                header = header  # blank lines keep the table going
            continue
        if is_separator(s):
            continue
        cells = split_row(s)
        if header is None:
            mapped = map_header(cells)
            if "name" in mapped.values():
                header = mapped
                cur = cur if (cur is not None and not cur["contacts"]) else new_job(None)
                continue
            # no header row: assume the prompt's column order
            header = {i: f for i, (f, _) in enumerate(HEADER_KEYS)}
        cur = cur or new_job(None)
        c = contact_from(cells, header)
        if c:
            cur["contacts"].append(c)
    return [j for j in jobs if j["contacts"] or j["posting_link"] or j["heading"]]


def main(argv=None) -> list[dict]:
    p = argparse.ArgumentParser()
    p.add_argument("file", nargs="?", default="-")
    p.add_argument("--role-folder")
    a = p.parse_args(argv)
    if a.file == "-":
        sys.stdin.reconfigure(encoding="utf-8")
    text = sys.stdin.read() if a.file == "-" else Path(a.file).read_text(encoding="utf-8-sig")
    jobs = parse(text)
    if a.role_folder:
        folder = Path(a.role_folder)
        if not folder.is_absolute() and not folder.exists():
            folder = C.ROOT / folder
        if not folder.is_dir():
            sys.exit(f"role folder not found: {folder}")
        if len(jobs) != 1:
            print(f"warning: {len(jobs)} job sections parsed; writing all of them", file=sys.stderr)
        data = jobs[0] if len(jobs) == 1 else {"jobs": jobs}
        (folder / "codex_contacts.json").write_text(json.dumps(data, indent=2, ensure_ascii=False),
                                                    encoding="utf-8")
    C.print_json(jobs)
    return jobs


if __name__ == "__main__":
    main()
