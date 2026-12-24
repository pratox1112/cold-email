"""Find and verify ONE picked person's work email, in the agreed order (setup file section 5).

  1. Published email (from the person's own page, a directory, a paper...)  -> accepted as 'published'
  2. Email-format guess, only with 2+ published addresses as evidence      -> accepted only if verified 'valid'
  3. Paid finders: Hunter then Apollo for universities/hospitals/pharma, Apollo then Hunter otherwise
  4. Verify anything not already 'valid' (ZeroBounce while it has credits, else Hunter verify)
Accept: work email, status valid, matching name and domain. Catch-all only when two independent
sources return the same address. Nothing else is ever returned as accepted.

Format memory: every accepted address at the company domain teaches data/email_formats.json its pattern.
With 2+ examples of one pattern, step 2 uses it automatically (before any paid finder); --format overrides.

employment_confirmed (second source that the person works there) is true when:
  Apollo matched the same person at an organization that fuzzy-matches the company (title recorded),
  or a format-built address verified 'valid' (not catch-all),
  or Hunter returned the address with sources on the company's own domain.

Usage:
  find_email.py --name "Jane Doe" --company "Acme" --domain acme.com --employer-type large_startup --date "Dec 20th"
                [--published-email x --published-source URL] [--format first.last --format-evidence 3]
                [--linkedin URL] [--apollo-id ID] [--max-credits 2] [--dry-run]
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import unicodedata

import apollo_reveal as ar
import common as C
import github_emails as gh
import hunter_lookup as hl
import millionverifier_verify as mv
import zerobounce_verify as zb

EMPLOYER_TYPES = ["big_tech", "large_company", "large_startup", "small_startup", "hospital_academic_lab",
                  "hospital_enterprise", "university", "pharma_biotech", "gov_contractor", "government",
                  "agency_staffing", "unknown"]  # docs/people-finder-system.md
HUNTER_FIRST = {"university", "hospital_academic_lab", "hospital_enterprise", "pharma_biotech"}
CATCH_ALL = {"catch-all", "catch_all", "accept_all", "accept-all"}
COST = {"zerobounce": 1.0, "millionverifier": 1.0, "hunter_verify": 0.5, "hunter_find": 1.0, "apollo": 1.0}
VERIFIERS = [("zerobounce", zb), ("millionverifier", mv)]  # tried in order, each while it has credits
MODES = ["free_first", "zerobounce_only", "full"]
FREE_MODES = {"free_first", "zerobounce_only"}  # start with published emails + ZeroBounce-checked format guesses
LOG_FIELDS = ["timestamp", "date", "company", "domain", "name", "employer_type", "email", "outcome",
              "verify_status", "credits_spent", "next_step", "sources_tried", "employment_confirmed"]


# ---------- helpers ----------

def _ascii(s: str) -> str:
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()


def name_parts(name: str) -> tuple[str, str]:
    toks = [re.sub(r"[^a-z]", "", t) for t in _ascii(name).replace("-", " ").split()]
    toks = [t for t in toks if t and t not in {"dr", "mr", "ms", "mrs", "prof", "phd", "md", "jr", "sr", "ii", "iii"}]
    if not toks:
        return "", ""
    return toks[0], toks[-1]


def build_from_format(fmt: str, name: str, domain: str) -> str | None:
    first, last = name_parts(name)
    if not first or not last:
        return None
    local = {
        "first.last": f"{first}.{last}", "firstlast": f"{first}{last}", "first_last": f"{first}_{last}",
        "first-last": f"{first}-{last}", "flast": f"{first[0]}{last}", "f.last": f"{first[0]}.{last}",
        "first": first, "firstl": f"{first}{last[0]}", "first.l": f"{first}.{last[0]}",
        "last.first": f"{last}.{first}", "lastf": f"{last}{first[0]}", "last": last,
    }.get(fmt.lower().strip())
    return f"{local}@{domain.lower()}" if local else None


def domain_ok(email: str, domain: str) -> bool:
    d = email.rsplit("@", 1)[-1].lower()
    domain = domain.lower()
    return d == domain or d.endswith("." + domain) or domain.endswith("." + d)


def name_ok(person: str, matched: str | None, email: str | None = None) -> bool:
    """The tool's matched name must share the last name (or be absent: the tool matched on our input).

    Some tools hide the surname ("Jane D"). That still counts when the first name matches, the initial matches
    and the address the tool returned contains the full surname.
    """
    if not matched:
        return True
    first, last = name_parts(person)
    m = _ascii(matched)
    if last and last in m:
        return True
    toks = [t.strip(".") for t in m.split()]
    local = _ascii((email or "").split("@")[0])
    return (bool(first and last and email) and len(toks) >= 2 and toks[0] == first
            and len(toks[-1]) == 1 and toks[-1] == last[0] and last in local)


# Patterns we learn and auto-apply (checked in this order; first match wins).
LEARN_PATTERNS = ["first.last", "first_last", "f.last", "first.l", "firstlast", "flast", "firstl", "first", "last"]
GENERIC_ORG_WORDS = {"inc", "llc", "ltd", "corp", "corporation", "co", "company", "the", "group", "holdings",
                     "health", "labs", "lab", "ai", "technologies", "technology", "tech", "systems", "software",
                     "solutions", "hq", "io"}


def detect_pattern(email: str, name: str) -> str | None:
    """Which known pattern produced this address's local part (None if it fits none)."""
    if not email or "@" not in email:
        return None
    local, domain = email.lower().rsplit("@", 1)
    for p in LEARN_PATTERNS:
        if build_from_format(p, name, domain) == f"{local}@{domain}":
            return p
    return None


def formats_path():
    return C.DATA / "email_formats.json"


def load_formats() -> dict:
    p = formats_path()
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def learn_format(email: str, name: str, source: str) -> str | None:
    """Record the pattern of an accepted address under its domain. Returns the pattern or None."""
    pat = detect_pattern(email, name)
    if not pat:
        return None
    domain = email.lower().rsplit("@", 1)[1]
    data = load_formats()
    d = data.setdefault(domain, {"pattern": None, "example_count": 0, "patterns": {}, "examples": []})
    if any(x["email"] == email.lower() for x in d["examples"]):
        return pat
    d["examples"].append({"email": email.lower(), "pattern": pat, "source": source, "added": C.now_iso()})
    d["patterns"][pat] = d["patterns"].get(pat, 0) + 1
    best = max(d["patterns"].items(), key=lambda kv: kv[1])
    d["pattern"], d["example_count"] = best
    C.DATA.mkdir(parents=True, exist_ok=True)
    formats_path().write_text(json.dumps(data, indent=2), encoding="utf-8")
    return pat


def known_format(domain: str) -> tuple[str, int] | None:
    """(pattern, examples) when the domain has 2+ examples of one pattern."""
    d = load_formats().get(domain.lower())
    if d and d.get("pattern") and d.get("example_count", 0) >= 2:
        return d["pattern"], d["example_count"]
    return None


def _org_tokens(s: str | None) -> set[str]:
    return {t for t in re.sub(r"[^a-z0-9 ]", " ", _ascii(s or "")).split() if t}


def org_matches(org: str | None, company: str) -> bool:
    """Fuzzy: 'Blossom' matches 'Blossom Health'. The shorter name's distinctive words must all appear."""
    a, b = _org_tokens(org), _org_tokens(company)
    if not a or not b:
        return False
    short, long_ = (a, b) if len(a) <= len(b) else (b, a)
    distinctive = short - GENERIC_ORG_WORDS
    if not distinctive:
        return short == long_
    return distinctive <= long_ or "".join(sorted(short)) == "".join(sorted(long_))


def _host(uri: str) -> str:
    m = re.match(r"^[a-z]+://([^/:?#]+)", (uri or "").lower())
    return m.group(1) if m else ""


def norm_status(s: str | None) -> str | None:
    if s is None:
        return None
    s = s.lower()
    if s in CATCH_ALL:
        return "catch_all"
    if s == "verified":  # Apollo's word for a verified address
        return "valid"
    return s


# ---------- the lookup ----------

class Lookup:
    def __init__(self, a):
        self.a = a
        self.out = {
            "name": a.name, "company": a.company, "domain": a.domain, "employer_type": a.employer_type,
            "email": None, "outcome": "none", "verify_status": None, "sources": [], "credits_spent": 0.0,
            "unverified_candidates": [], "next_step": None,
            "employment_confirmed": False, "employment_evidence": [], "format_learned": None,
        }
        self.catch_all_seen: dict[str, set] = {}
        self.has_credits: dict[str, bool] = {}
        self.free_stage = a.mode in FREE_MODES

    # budget
    def can_spend(self, cost: float) -> bool:
        return self.out["credits_spent"] + cost <= self.a.max_credits + 1e-9

    def spend(self, cost: float):
        self.out["credits_spent"] = round(self.out["credits_spent"] + cost, 2)

    def note(self, **kw):
        self.out["sources"].append(kw)

    def accept(self, email: str, outcome: str, status: str | None):
        self.out.update({"email": email, "outcome": outcome, "verify_status": status, "next_step": "draft"})
        if not self.a.dry_run and domain_ok(email, self.a.domain):
            self.out["format_learned"] = learn_format(email, self.a.name, outcome)
        return True

    def confirm_employment(self, source: str, detail: str):
        self.out["employment_confirmed"] = True
        self.out["employment_evidence"].append({"source": source, "detail": detail})

    def _verifier_ready(self, name: str, mod) -> bool:
        """Whether a credit-based verifier has a key and credits left (checked once per lookup)."""
        if name not in self.has_credits:
            try:
                self.has_credits[name] = mod.credits() > 0
            except (Exception, SystemExit) as e:  # noqa: BLE001 - SystemExit = no key stored
                self.note(source=name, error=str(e)[:120])
                self.has_credits[name] = False
        return self.has_credits[name]

    # verification: ZeroBounce, then MillionVerifier, while they have credits; else Hunter verify.
    # In the free stage (zerobounce_only, and free_first before its API fallback) only ZeroBounce is used.
    def verify(self, email: str) -> str | None:
        a = self.a
        zb_only = self.free_stage
        for i, (name, mod) in enumerate(VERIFIERS):
            if zb_only and name != "zerobounce":
                break
            if a.dry_run:
                if i > 0:
                    break  # a dry run only shows the first step
            elif not self._verifier_ready(name, mod):
                continue
            if not self.can_spend(COST[name]):
                continue
            r = mod.validate(email, a.company, a.date, dry_run=a.dry_run)
            if r.get("status") == "no_credits":
                self.has_credits[name] = False
                continue
            if not r.get("cached") and r.get("status") != "dry_run":
                self.spend(COST[name])
            self.note(source=name, email=email, status=r.get("status"))
            return norm_status(r.get("status"))
        if zb_only:
            self.note(source="verify", email=email, status="zerobounce_unavailable")
            return None
        if self.can_spend(COST["hunter_verify"]):
            r = hl.api_verify(email, a.company, a.date, dry_run=a.dry_run)
            res = r.get("result") or {}
            if not r.get("cached") and r.get("status") != "dry_run":
                self.spend(COST["hunter_verify"])
            status = res.get("status") if res else r.get("status")
            self.note(source="hunter_verify", email=email, status=status)
            return norm_status(status)
        self.note(source="verify", email=email, status="skipped_no_budget")
        return None

    def consider(self, email: str, source: str, tool_status: str | None, matched_name: str | None) -> bool:
        """Apply the acceptance rules to an address a tool returned. True if accepted."""
        if C.is_personal(email):
            self.note(source=source, email=None, status="personal_email_discarded")
            return False
        if not domain_ok(email, self.a.domain) or not name_ok(self.a.name, matched_name, email):
            self.out["unverified_candidates"].append({"email": email, "source": source,
                                                      "reason": "name or domain mismatch"})
            return False
        status = norm_status(tool_status)
        if status != "valid":
            status = self.verify(email) or status
        if status == "valid":
            return self.accept(email, source, status)
        if status == "catch_all":
            seen = self.catch_all_seen.setdefault(email.lower(), set())
            seen.add(source)
            if len(seen) >= 2:
                return self.accept(email, "catch_all_two_sources", status)
        self.out["unverified_candidates"].append({"email": email, "source": source, "status": status})
        return False

    def try_format(self, fmt: str, label: str, examples: int | None = None) -> bool:
        """Build from a format and accept only a 'valid' verdict (catch-all never accepted from format alone)."""
        guess = build_from_format(fmt, self.a.name, self.a.domain)
        if not guess:
            self.note(source=label, status="unknown_format_or_name")
            return False
        status = self.verify(guess)
        self.note(source=label, email=guess, status=status, format=fmt, examples=examples)
        if status == "valid":
            self.accept(guess, "format_verified", status)
            self.confirm_employment(label, f"{guess} built from {fmt} verified valid (mailbox exists, not catch-all)")
            return True
        if status == "catch_all":
            self.catch_all_seen.setdefault(guess.lower(), set()).add("format")
        self.out["unverified_candidates"].append({"email": guess, "source": label, "status": status})
        return False

    def run(self) -> dict:
        a = self.a
        # 1. published
        if a.published_email:
            e = a.published_email.strip()
            if C.is_personal(e):
                self.note(source="published", status="personal_email_rejected")
            else:
                # Published with the person's name, so it's accepted unless a verifier says invalid.
                # Verification is optional (only if budget allows) and never blocks acceptance.
                # zerobounce_only keeps its few checks for format guesses, which need them more.
                status = (self.verify(e) if self.can_spend(COST["hunter_verify"])
                          and a.mode not in FREE_MODES else None)
                self.note(source="published", email=e, source_url=a.published_source, status=status,
                          other_domain=not domain_ok(e, a.domain))
                if status == "invalid":
                    self.out["unverified_candidates"].append({"email": e, "source": "published",
                                                              "status": "invalid"})
                else:
                    self.accept(e, "published", status)
                    return self.finish()

        # 1b. public GitHub commits (free): an address at the company's domain, committed under the person's name
        if not a.no_github and not a.dry_run:
            try:
                g = gh.find(a.name, a.domain)
            except Exception as e:  # noqa: BLE001 - GitHub down or rate limited: just move on
                g = {"status": "error", "best": None, "error": str(e)[:120]}
            self.note(source="github", email=g.get("best"), status=g.get("status"), detail=g.get("source"))
            if g.get("best"):
                self.out["github_work_emails"] = g.get("work_emails")
                self.accept(g["best"], "published_github", None)
                return self.finish()

        # 2. format guess (needs 2+ examples: --format flags override, else the remembered format)
        if a.format:
            if (a.format_evidence or 0) < 2:
                self.note(source="format", status="skipped_insufficient_evidence")
            elif self.try_format(a.format, "format"):
                return self.finish()
        else:
            known = known_format(a.domain)
            if known and self.try_format(known[0], "format_memory", examples=known[1]):
                return self.finish()

        # 3. paid finders (never in zerobounce_only mode)
        if a.mode == "zerobounce_only":
            self.note(source="finders", status="skipped_zerobounce_only")
            return self.finish()
        if a.mode == "free_first":
            # The free stage found nothing: fall back to the API keys.
            self.free_stage = False
            self.note(source="free_stage", status="no_email_falling_back_to_apis")
            # A format guess ZeroBounce couldn't check gets the next verifier first (cheaper than a finder).
            for c in [c for c in self.out["unverified_candidates"]
                      if c.get("status") is None and str(c.get("source", "")).startswith("format")]:
                status = self.verify(c["email"])
                c["status"] = status
                if status == "valid":
                    self.accept(c["email"], "format_verified", status)
                    self.confirm_employment(c["source"], f"{c['email']} built from the domain's format, verified "
                                                         "valid (mailbox exists, not catch-all)")
                    return self.finish()
                if status == "catch_all":
                    self.catch_all_seen.setdefault(c["email"].lower(), set()).add("format")
        order = ["hunter", "apollo"] if a.employer_type in HUNTER_FIRST else ["apollo", "hunter"]
        for tool in order:
            cost = COST["hunter_find"] if tool == "hunter" else COST["apollo"]
            if not self.can_spend(cost):
                self.note(source=tool, status="skipped_no_budget")
                continue
            if tool == "hunter":
                r = hl.api_find(a.company, a.date, a.domain, a.name, dry_run=a.dry_run)
                if r.get("status") in ("cap_reached", "dry_run"):
                    self.note(source="hunter", status=r["status"])
                    continue
                if not r.get("cached"):
                    self.spend(cost)
                res = r.get("result") or {}
                email, tstatus, matched = res.get("email"), res.get("verification"), res.get("name")
                at_domain = [u for u in (res.get("sources") or []) if domain_ok("x@" + _host(u), a.domain)]
                if email and at_domain and domain_ok(email, a.domain) and name_ok(a.name, matched, email):
                    self.confirm_employment("hunter", f"Hunter found {email} on the company's own site: "
                                            + ", ".join(at_domain[:3]))
            else:
                first, last = name_parts(a.name)
                r = ar.reveal(a.company, a.date, apollo_id=a.apollo_id, first=first, last=last,
                              domain=a.domain, dry_run=a.dry_run)
                if r.get("status") in ("cap_reached", "dry_run"):
                    self.note(source="apollo", status=r["status"])
                    continue
                if not r.get("cached"):
                    self.spend(cost)
                if r.get("personal_email_discarded"):
                    self.note(source="apollo", status="personal_email_discarded")
                email, tstatus, matched = r.get("email"), r.get("email_status"), r.get("name")
                if r.get("status") == "found" and matched and name_ok(a.name, matched, email) \
                        and org_matches(r.get("organization"), a.company):
                    self.out["apollo_title"] = r.get("title")
                    self.confirm_employment("apollo", f"Apollo: {matched}, {r.get('title') or 'title unknown'} "
                                            f"at {r.get('organization')}")
            self.note(source=tool, email=email, status=tstatus or ("not_found" if not email else None))
            if email and self.consider(email, tool, tstatus, matched):
                return self.finish()

        return self.finish()

    def finish(self) -> dict:
        self.out["mode"] = self.a.mode
        if not self.out["email"]:
            unchecked = [c for c in self.out["unverified_candidates"] if c.get("status") is None]
            if self.a.dry_run:
                self.out["next_step"] = "dry_run_plan_only"
            elif self.a.mode == "zerobounce_only" and unchecked:
                self.out["next_step"] = "format_guess_needs_user_ok"  # ZeroBounce out: the user decides
            else:
                self.out["next_step"] = "linkedin_outreach"
        if not self.a.dry_run:
            log(self.a, self.out)
        return self.out


def log(a, out: dict) -> None:
    path = C.DATA / "email_lookups.csv"
    C.DATA.mkdir(parents=True, exist_ok=True)
    new = not path.exists()
    if not new:  # an older file without the newer columns gets its header upgraded once
        with path.open(newline="", encoding="utf-8") as f:
            r = csv.DictReader(f)
            old_rows, old_fields = list(r), r.fieldnames
        if old_fields != LOG_FIELDS:
            with path.open("w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=LOG_FIELDS)
                w.writeheader()
                w.writerows({k: row.get(k, "") for k in LOG_FIELDS} for row in old_rows)
    with path.open("a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=LOG_FIELDS)
        if new:
            w.writeheader()
        w.writerow({
            "employment_confirmed": "Y" if out.get("employment_confirmed") else "N",
            "timestamp": C.now_iso(), "date": a.date, "company": a.company, "domain": a.domain, "name": a.name,
            "employer_type": a.employer_type, "email": out["email"] or "", "outcome": out["outcome"],
            "verify_status": out["verify_status"] or "", "credits_spent": out["credits_spent"],
            "next_step": out["next_step"],
            "sources_tried": ";".join(f"{s.get('source')}:{s.get('status')}" for s in out["sources"]),
        })


def parse(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--name", required=True)
    p.add_argument("--company", required=True)
    p.add_argument("--domain", required=True)
    p.add_argument("--employer-type", required=True, choices=EMPLOYER_TYPES)
    p.add_argument("--date", required=True)
    p.add_argument("--published-email")
    p.add_argument("--published-source")
    p.add_argument("--format")
    p.add_argument("--format-evidence", type=int, default=0)
    p.add_argument("--linkedin")
    p.add_argument("--apollo-id")
    p.add_argument("--max-credits", type=float, default=2)
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--no-github", action="store_true", help="skip the public GitHub commit search")
    p.add_argument("--mode", choices=MODES,
                   help="free_first: published emails and ZeroBounce-checked format guesses, then the APIs only if "
                        "that found nothing. zerobounce_only: never the APIs. full: APIs and every verifier. "
                        "Default: config.json lookup_mode, else full.")
    a = p.parse_args(argv)
    if not a.mode:
        try:
            a.mode = C.load_config().get("lookup_mode", "full")
        except SystemExit:
            a.mode = "full"
    return a


def main(argv=None) -> dict:
    out = Lookup(parse(argv)).run()
    C.print_json(out)
    return out


if __name__ == "__main__":
    main()
