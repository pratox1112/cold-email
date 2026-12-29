"""Block commits that would make a real contact's name or email public.

Reads the names and emails of real people from the gitignored data/ and roles/
folders (and your own details from config.json) and fails if any of them appear
in the staged changes. The lists are read at commit time, so this file holds no
personal data itself.

Run by .git/hooks/pre-commit. Manual use:
    .venv\\Scripts\\python.exe scripts\\check_private.py           # staged changes
    .venv\\Scripts\\python.exe scripts\\check_private.py --all     # every tracked file
"""
import argparse
import csv
import glob
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
NAME_COLS = {"name", "person", "full_name", "contact_name", "first_name", "last_name"}
CONFIG_KEYS = {"first_name", "last_name", "full_name", "name", "gmail", "email", "phone", "linkedin"}
SAFE_DOMAINS = {"acme.com", "acme.org", "example.com", "example.org", "x.org", "y.com", "b.com",
                "domain.com", "users.noreply.github.com"}


def private_terms():
    names, emails = set(), set()
    for f in glob.glob(str(ROOT / "data" / "**" / "*.csv"), recursive=True):
        try:
            with open(f, encoding="utf-8", errors="ignore") as fh:
                for row in csv.DictReader(fh):
                    for k, v in row.items():
                        if not k or not v:
                            continue
                        if k.strip().lower() in NAME_COLS:
                            names.add(v.strip())
                        emails.update(e.lower() for e in EMAIL_RE.findall(v))
        except OSError:
            pass
    for f in glob.glob(str(ROOT / "roles" / "**" / "*.json"), recursive=True):
        try:
            text = Path(f).read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        emails.update(e.lower() for e in EMAIL_RE.findall(text))
        names.update(re.findall(r'"name"\s*:\s*"([^"]+)"', text))
    try:
        cfg = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
        for k, v in cfg.items():
            if isinstance(v, str) and v.strip() and k in CONFIG_KEYS:
                (emails if "@" in v else names).add(v.strip().lower() if "@" in v else v.strip())
    except (OSError, ValueError):
        pass
    emails = {e for e in emails if e.split("@", 1)[1] not in SAFE_DOMAINS}
    terms = set(emails)
    for n in names:
        n = re.sub(r"\s+", " ", n).strip()
        if len(n) < 4:
            continue
        parts = [p for p in re.split(r"[\s.]+", n) if p]
        if len(parts) == 1:
            terms.add(single(n))  # a lone first name: matched only as a capitalised word
            continue
        terms.add(n.lower())
        if len(parts[-1]) >= 5:  # distinctive surnames on their own
            terms.add(single(parts[-1]))
    return terms


def single(word: str) -> str:
    """Single words are kept capitalised and matched case-sensitively, so a contact named Hope
    is caught in prose ("Hope") but not in code or ordinary words
    ("pytest.hope", "hope")."""
    return word[:1].upper() + word[1:].lower()


def staged_text():
    out = subprocess.run(["git", "diff", "--cached", "-U0", "--no-color"], cwd=ROOT,
                         capture_output=True, text=True, encoding="utf-8", errors="ignore").stdout
    hits, current = [], None
    for line in out.splitlines():
        if line.startswith("+++ "):
            current = line[6:] if line.startswith("+++ b/") else None
        elif line.startswith("+") and current:
            hits.append((current, line[1:]))
    return hits


def tracked_text():
    files = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True).stdout.split()
    lines = []
    for f in files:
        try:
            for ln in (ROOT / f).read_text(encoding="utf-8", errors="ignore").splitlines():
                lines.append((f, ln))
        except OSError:
            pass
    return lines


def find_leaks(lines, terms):
    """Full names and emails match in any case; single words (see single()) match only capitalised
    and not as part of a dotted identifier."""
    leaks = []
    for path, line in lines:
        low = line.lower()
        for t in terms:
            if " " in t or "@" in t:
                hit = re.search(r"(?<![\w])" + re.escape(t.lower()) + r"(?![\w])", low)
            else:
                hit = re.search(r"(?<![\w.])" + re.escape(t) + r"(?![\w])", line)
            if hit:
                leaks.append((path, t))
    return sorted(set(leaks))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--all", action="store_true", help="Scan every tracked file, not just staged changes")
    args = ap.parse_args(argv)
    terms = private_terms()
    leaks = find_leaks(tracked_text() if args.all else staged_text(), terms)
    if leaks:
        print("Blocked: real names or emails would become public:", file=sys.stderr)
        for path, t in leaks:
            print(f"  {path}: {t}", file=sys.stderr)
        print("Replace them with placeholders (Jane Doe, jane@acme.com) and try again.", file=sys.stderr)
        return 1
    print(f"check_private: OK ({len(terms)} private terms checked)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
