"""find_email waterfall and the lookup scripts, with every HTTP call mocked (no network)."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import apollo_reveal as ar  # noqa: E402
import common as C  # noqa: E402
import find_email as fe  # noqa: E402
import hunter_lookup as hl  # noqa: E402
import zerobounce_verify as zb  # noqa: E402

CFG = {"caps_per_company_per_date": {"apollo": 2, "hunter": 2, "zerobounce": 99}}


@pytest.fixture(autouse=True)
def sandbox(tmp_path, monkeypatch):
    monkeypatch.setattr(C, "DATA", tmp_path / "data")
    monkeypatch.setattr(C, "CACHE", tmp_path / "data" / "cache")
    monkeypatch.setattr(C, "load_config", lambda: CFG)
    monkeypatch.setattr(C, "get_api_key", lambda s: "TESTKEY")

    def no_network(*a, **k):
        raise AssertionError("network call attempted")
    import requests
    monkeypatch.setattr(requests, "get", no_network)
    monkeypatch.setattr(requests, "post", no_network)
    return tmp_path


class Calls:
    """Records which mocked tools were called."""
    def __init__(self):
        self.log = []


@pytest.fixture
def tools(monkeypatch):
    calls = Calls()
    state = {"zb": {}, "hunter_find": None, "apollo": None, "hunter_verify": {}}

    monkeypatch.setattr(zb, "credits", lambda: 5)

    def zb_validate(email, company="", date="", dry_run=False):
        calls.log.append(("zb", email))
        return {"email": email, "status": state["zb"].get(email, "unknown"), "cached": False}
    monkeypatch.setattr(zb, "validate", zb_validate)

    def h_find(company, date, domain, name, dry_run=False, over_cap=False):
        calls.log.append(("hunter_find", name))
        return state["hunter_find"] or {"cached": False, "result": {"email": None}}
    monkeypatch.setattr(hl, "api_find", h_find)

    def h_verify(email, company="", date="", dry_run=False):
        calls.log.append(("hunter_verify", email))
        return {"cached": False, "result": {"email": email, "status": state["hunter_verify"].get(email, "unknown")}}
    monkeypatch.setattr(hl, "api_verify", h_verify)

    def a_reveal(company, date, **kw):
        calls.log.append(("apollo", kw.get("first")))
        return state["apollo"] or {"status": "not_found", "email": None, "cached": False}
    monkeypatch.setattr(ar, "reveal", a_reveal)
    return calls, state


def run(*extra, et="large_startup", max_credits=3):
    args = ["--name", "Jane Doe", "--company", "Acme", "--domain", "acme.com", "--employer-type", et,
            "--date", "Dec 20th", "--max-credits", str(max_credits), *extra]
    return fe.Lookup(fe.parse(args)).run()


def test_published_email_accepted(tools):
    calls, state = tools
    state["zb"]["jane.doe@acme.com"] = "valid"
    out = run("--published-email", "jane.doe@acme.com", "--published-source", "https://acme.com/team")
    assert out["email"] == "jane.doe@acme.com" and out["outcome"] == "published"
    assert not any(c[0] in ("hunter_find", "apollo") for c in calls.log)


def test_published_email_accepted_without_verifier_budget(tools):
    calls, _ = tools
    out = run("--published-email", "jane.doe@acme.com", max_credits=0)
    assert out["outcome"] == "published" and calls.log == []


def test_format_guess_valid_is_accepted(tools):
    calls, state = tools
    state["zb"]["jane.doe@acme.com"] = "valid"
    out = run("--format", "first.last", "--format-evidence", "3")
    assert out["email"] == "jane.doe@acme.com" and out["outcome"] == "format_verified"


def test_format_guess_catch_all_is_rejected(tools):
    calls, state = tools
    state["zb"]["jane.doe@acme.com"] = "catch-all"
    out = run("--format", "first.last", "--format-evidence", "3", max_credits=1)
    assert out["email"] is None and out["next_step"] == "linkedin_outreach"
    assert any(c["email"] == "jane.doe@acme.com" for c in out["unverified_candidates"])


def test_format_needs_two_examples(tools):
    calls, _ = tools
    out = run("--format", "first.last", "--format-evidence", "1", max_credits=0)
    assert not any(c[0] == "zb" for c in calls.log)
    assert out["sources"][0]["status"] == "skipped_insufficient_evidence"


def test_hunter_hit_for_hospital(tools):
    calls, state = tools
    state["hunter_find"] = {"cached": False, "result": {"email": "jdoe@acme.com", "verification": "valid",
                                                        "name": "Jane Doe"}}
    out = run(et="hospital_enterprise")
    assert out["outcome"] == "hunter" and out["email"] == "jdoe@acme.com"
    assert [c[0] for c in calls.log] == ["hunter_find"]  # Hunter first, Apollo never called


def test_apollo_hit_for_company(tools):
    calls, state = tools
    state["apollo"] = {"status": "found", "email": "jane@acme.com", "email_status": "verified",
                       "name": "Jane Doe", "cached": False}
    out = run()
    assert out["outcome"] == "apollo" and out["email"] == "jane@acme.com"
    assert [c[0] for c in calls.log] == ["apollo"]


def test_unverified_tool_result_gets_verified(tools):
    calls, state = tools
    state["apollo"] = {"status": "found", "email": "jane@acme.com", "email_status": "guessed",
                       "name": "Jane Doe", "cached": False}
    state["zb"]["jane@acme.com"] = "valid"
    out = run()
    assert out["outcome"] == "apollo" and ("zb", "jane@acme.com") in calls.log


def test_catch_all_accepted_only_with_two_sources(tools):
    calls, state = tools
    state["apollo"] = {"status": "found", "email": "jane@acme.com", "email_status": "guessed",
                       "name": "Jane Doe", "cached": False}
    state["hunter_find"] = {"cached": False, "result": {"email": "jane@acme.com", "verification": "accept_all",
                                                        "name": "Jane Doe"}}
    state["zb"]["jane@acme.com"] = "catch-all"
    out = run(max_credits=5)
    assert out["outcome"] == "catch_all_two_sources" and out["email"] == "jane@acme.com"


def test_nothing_found_goes_to_linkedin(tools):
    calls, _ = tools
    out = run()
    assert out["email"] is None and out["outcome"] == "none" and out["next_step"] == "linkedin_outreach"
    log = (C.DATA / "email_lookups.csv").read_text(encoding="utf-8")
    assert "linkedin_outreach" in log


def test_name_mismatch_not_accepted(tools):
    calls, state = tools
    state["apollo"] = {"status": "found", "email": "bob@acme.com", "email_status": "verified",
                       "name": "Bob Smith", "cached": False}
    out = run()
    assert out["email"] is None
    assert out["unverified_candidates"][0]["reason"] == "name or domain mismatch"


def test_personal_email_from_finder_discarded(tools):
    calls, state = tools
    state["apollo"] = {"status": "found", "email": "jane.doe@gmail.com", "email_status": "verified",
                       "name": "Jane Doe", "cached": False}
    out = run()
    assert out["email"] is None
    assert any(s.get("status") == "personal_email_discarded" for s in out["sources"])


def test_apollo_reveal_discards_personal_email(monkeypatch):
    class R:
        status_code = 200
        text = ""
        @staticmethod
        def json():
            return {"person": {"name": "Jane Doe", "email": "jane@gmail.com", "email_status": "verified",
                               "organization": {"name": "Acme"}}}
    import requests
    monkeypatch.setattr(requests, "post", lambda *a, **k: R())
    out = ar.reveal("Acme", "Dec 20th", first="Jane", last="Doe", domain="acme.com")
    assert out["email"] is None and out["personal_email_discarded"] is True


def test_apollo_placeholder_email_treated_as_none():
    assert ar._clean_email("email_not_unlocked@domain.com") == (None, False)


def test_cap_stops_paid_lookup(monkeypatch):
    for _ in range(2):  # cap for apollo is 2 in CFG
        C.ledger_append("apollo", {"timestamp": "t", "service": "apollo", "company": "Acme",
                                   "date": "Dec 20th", "lookup_key": "x", "status": "attempt"})
    out = ar.reveal("Acme", "Dec 20th", first="Jane", last="Doe", domain="acme.com")  # requests.post would raise
    assert out["status"] == "cap_reached"


def test_cap_stop_in_waterfall(monkeypatch):
    for svc in ("apollo", "hunter"):
        for _ in range(2):
            C.ledger_append(svc, {"timestamp": "t", "service": svc, "company": "Acme",
                                  "date": "Dec 20th", "lookup_key": "x", "status": "attempt"})
    monkeypatch.setattr(zb, "credits", lambda: 0)
    out = run()  # real hunter/apollo functions; both capped, so no network call happens
    assert out["email"] is None and out["next_step"] == "linkedin_outreach"
    assert {s["source"]: s["status"] for s in out["sources"]} == {"apollo": "cap_reached", "hunter": "cap_reached"}


def test_verify_attempts_do_not_count_toward_cap():
    C.ledger_append("hunter", {"timestamp": "t", "service": "hunter", "company": "Acme", "date": "Dec 20th",
                               "lookup_key": "v", "status": "verify_attempt"})
    C.ledger_append("hunter", {"timestamp": "t", "service": "hunter", "company": "Acme", "date": "Dec 20th",
                               "lookup_key": "r", "status": "result"})
    assert C.ledger_count("hunter", "Acme", "Dec 20th") == 0


def test_build_from_format():
    assert fe.build_from_format("first.last", "Dr. José García-López", "x.org") == "jose.lopez@x.org"
    assert fe.build_from_format("flast", "Jane Doe", "X.org") == "jdoe@x.org"
    assert fe.build_from_format("weird", "Jane Doe", "x.org") is None
