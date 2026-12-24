"""find_email waterfall and the lookup scripts, with every HTTP call mocked (no network)."""
import json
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

    def g_find(name, domain):
        state.setdefault("github_calls", []).append(name)  # kept apart from calls.log (the paid tools)
        return state.get("github") or {"status": "not_found", "best": None}
    monkeypatch.setattr(fe.gh, "find", g_find)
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
    assert [x for x in out["sources"] if x["source"] != "github"][0]["status"] == "skipped_insufficient_evidence"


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
    assert {s["source"]: s["status"] for s in out["sources"] if s["source"] != "github"} == {"apollo": "cap_reached", "hunter": "cap_reached"}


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


# ---------- MillionVerifier ----------

import millionverifier_verify as mv  # noqa: E402


@pytest.fixture
def mv_tool(monkeypatch):
    state = {"credits": 5, "status": {}}
    calls = []
    monkeypatch.setattr(mv, "credits", lambda: state["credits"])

    def mv_validate(email, company="", date="", dry_run=False):
        calls.append(email)
        return {"email": email, "status": state["status"].get(email, "unknown"), "cached": False}
    monkeypatch.setattr(mv, "validate", mv_validate)
    return calls, state


def test_mv_used_when_zerobounce_is_out(tools, mv_tool, monkeypatch):
    calls, state = tools
    mv_calls, mv_state = mv_tool
    monkeypatch.setattr(zb, "credits", lambda: 0)
    mv_state["status"]["jane.doe@acme.com"] = "valid"
    out = run("--format", "first.last", "--format-evidence", "3")
    assert out["email"] == "jane.doe@acme.com" and mv_calls == ["jane.doe@acme.com"]
    assert not any(c[0] in ("zb", "hunter_verify") for c in calls.log)
    assert any(s.get("source") == "millionverifier" for s in out["sources"])


def test_mv_skipped_while_zerobounce_has_credits(tools, mv_tool):
    calls, state = tools
    mv_calls, _ = mv_tool
    state["zb"]["jane.doe@acme.com"] = "valid"
    run("--format", "first.last", "--format-evidence", "3")
    assert mv_calls == []


def test_hunter_verify_when_both_verifiers_out(tools, mv_tool, monkeypatch):
    calls, state = tools
    mv_calls, mv_state = mv_tool
    monkeypatch.setattr(zb, "credits", lambda: 0)
    mv_state["credits"] = 0
    state["hunter_verify"]["jane.doe@acme.com"] = "valid"
    out = run("--format", "first.last", "--format-evidence", "3")
    assert mv_calls == [] and ("hunter_verify", "jane.doe@acme.com") in calls.log
    assert out["email"] == "jane.doe@acme.com"


def test_mv_missing_key_falls_through(tools, monkeypatch):
    calls, state = tools
    monkeypatch.setattr(zb, "credits", lambda: 0)

    def no_key(s):
        raise SystemExit("No millionverifier API key")
    monkeypatch.setattr(C, "get_api_key", no_key)
    state["hunter_verify"]["jane.doe@acme.com"] = "valid"
    out = run("--format", "first.last", "--format-evidence", "3")
    assert out["email"] == "jane.doe@acme.com" and ("hunter_verify", "jane.doe@acme.com") in calls.log


@pytest.mark.parametrize("raw,mapped", [("ok", "valid"), ("catch_all", "catch-all"), ("catch-all", "catch-all"),
                                        ("invalid", "invalid"), ("disposable", "invalid"), ("unknown", "unknown"),
                                        ("unverified", "unknown"), (None, "unknown")])
def test_mv_status_map(raw, mapped):
    assert mv.map_status(raw) == mapped
    assert fe.norm_status(mv.map_status(raw)) in ("valid", "catch_all", "invalid", "unknown")


def test_mv_validate_caches_and_ledgers(monkeypatch):
    import requests
    seen = []

    class R:
        status_code = 200

        def __init__(self, data):
            self._d = data
            self.text = json.dumps(data)

        def json(self):
            return self._d

    def fake_get(url, params=None, timeout=None):
        seen.append(url)
        if url.endswith("/credits"):
            return R({"credits": 99})
        return R({"email": params["email"], "result": "ok", "subresult": "ok", "free": False, "role": False})
    monkeypatch.setattr(requests, "get", fake_get)
    r1 = mv.validate("Jane@Acme.com", "Acme", "Dec 20th")
    r2 = mv.validate("jane@acme.com", "Acme", "Dec 20th")
    assert r1["status"] == "valid" and not r1["cached"] and r2["cached"]
    assert sum(not u.endswith("/credits") for u in seen) == 1
    rows = (C.DATA / "millionverifier_ledger.csv").read_text(encoding="utf-8")
    assert "verify_attempt" in rows and "TESTKEY" not in rows


def test_mv_error_hides_key(monkeypatch):
    import requests

    class R:
        status_code = 401
        text = "bad key TESTKEY"
    monkeypatch.setattr(requests, "get", lambda *a, **k: R())
    with pytest.raises(RuntimeError) as e:
        mv.credits()
    assert "TESTKEY" not in str(e.value)


# ---------- zerobounce_only mode ----------

def test_zb_only_never_calls_finders_or_other_verifiers(tools, mv_tool):
    calls, state = tools
    mv_calls, _ = mv_tool
    state["apollo"] = {"status": "found", "email": "jane@acme.com", "email_status": "verified",
                       "name": "Jane Doe", "cached": False}
    out = run("--mode", "zerobounce_only")
    assert out["email"] is None and calls.log == [] and mv_calls == []
    assert any(s.get("status") == "skipped_zerobounce_only" for s in out["sources"])


def test_zb_only_format_guess_verified_by_zerobounce(tools):
    calls, state = tools
    state["zb"]["jane.doe@acme.com"] = "valid"
    out = run("--mode", "zerobounce_only", "--format", "first.last", "--format-evidence", "3")
    assert out["email"] == "jane.doe@acme.com" and calls.log == [("zb", "jane.doe@acme.com")]


def test_zb_only_out_of_credits_asks_user(tools, mv_tool, monkeypatch):
    calls, state = tools
    mv_calls, _ = mv_tool
    monkeypatch.setattr(zb, "credits", lambda: 0)
    out = run("--mode", "zerobounce_only", "--format", "first.last", "--format-evidence", "3")
    assert out["email"] is None and out["next_step"] == "format_guess_needs_user_ok"
    assert calls.log == [] and mv_calls == []  # no Hunter verify fallback, no MillionVerifier
    assert out["unverified_candidates"][0]["email"] == "jane.doe@acme.com"


def test_zb_only_published_email_spends_no_check(tools):
    calls, _ = tools
    out = run("--mode", "zerobounce_only", "--published-email", "jane@acme.com")
    assert out["email"] == "jane@acme.com" and out["outcome"] == "published" and calls.log == []


def test_mode_from_config(tools, monkeypatch):
    calls, state = tools
    monkeypatch.setattr(C, "load_config", lambda: {**CFG, "lookup_mode": "zerobounce_only"})
    state["apollo"] = {"status": "found", "email": "jane@acme.com", "email_status": "verified",
                       "name": "Jane Doe", "cached": False}
    out = run()
    assert out["mode"] == "zerobounce_only" and calls.log == []


# ---------- free_first mode and the GitHub step ----------

def test_github_email_accepted_free(tools):
    calls, state = tools
    state["github"] = {"status": "found", "best": "jdoe@acme.com", "source": "GitHub commits: acme/x (latest 2025-01-01)",
                       "work_emails": [{"email": "jdoe@acme.com", "commits": 9}]}
    out = run("--mode", "free_first")
    assert out["email"] == "jdoe@acme.com" and out["outcome"] == "published_github"
    assert calls.log == [] and out["credits_spent"] == 0


def test_no_github_flag_skips_search(tools):
    _, state = tools
    run("--mode", "free_first", "--no-github")
    assert "github_calls" not in state


def test_free_first_falls_back_to_apis(tools):
    calls, state = tools
    state["apollo"] = {"status": "found", "email": "jane@acme.com", "email_status": "verified",
                       "name": "Jane Doe", "cached": False}
    out = run("--mode", "free_first")
    assert out["email"] == "jane@acme.com" and out["outcome"] == "apollo"
    assert any(s.get("status") == "no_email_falling_back_to_apis" for s in out["sources"])


def test_free_first_format_verified_by_zerobounce_no_apis(tools):
    calls, state = tools
    state["zb"]["jane.doe@acme.com"] = "valid"
    out = run("--mode", "free_first", "--format", "first.last", "--format-evidence", "3")
    assert out["outcome"] == "format_verified" and calls.log == [("zb", "jane.doe@acme.com")]


def test_free_first_unchecked_guess_gets_hunter_verify_before_finders(tools, mv_tool, monkeypatch):
    calls, state = tools
    mv_tool[1]["credits"] = 0
    monkeypatch.setattr(zb, "credits", lambda: 0)
    state["hunter_verify"]["jane.doe@acme.com"] = "valid"
    out = run("--mode", "free_first", "--format", "first.last", "--format-evidence", "3")
    assert out["email"] == "jane.doe@acme.com" and out["outcome"] == "format_verified"
    assert calls.log == [("hunter_verify", "jane.doe@acme.com")]  # no finder spent


def test_free_first_published_spends_nothing(tools):
    calls, _ = tools
    out = run("--mode", "free_first", "--published-email", "jane@acme.com")
    assert out["outcome"] == "published" and calls.log == []


def test_github_find_filters_to_work_domain(monkeypatch):
    import requests
    import github_emails as gh

    def item(name, email, repo, date):
        return {"commit": {"author": {"name": name, "email": email, "date": date}},
                "repository": {"full_name": repo}}

    class R:
        status_code = 200

        def raise_for_status(self):
            pass

        def json(self):
            return {"items": [item("Jane Doe", "jdoe@acme.com", "acme/a", "2024-01-01T00:00:00Z"),
                              item("Jane Doe", "jdoe@acme.com", "acme/b", "2025-03-01T00:00:00Z"),
                              item("Jane Doe", "jane@gmail.com", "me/x", "2025-01-01T00:00:00Z"),
                              item("Jane Doe", "123+jane@users.noreply.github.com", "me/y", "2025-01-01T00:00:00Z"),
                              item("Janet Doe", "janet@acme.com", "acme/c", "2025-01-01T00:00:00Z")]}
    monkeypatch.setattr(requests, "get", lambda *a, **k: R())
    out = gh.find("Jane Doe", "acme.com")
    assert out["best"] == "jdoe@acme.com" and out["work_emails"][0]["commits"] == 2
    assert out["work_emails"][0]["latest"] == "2025-03-01" and out["other_emails_ignored"] == 2
    assert "gmail" not in json.dumps(out)


@pytest.mark.parametrize("matched,email,ok", [
    ("Dana Q", "dana.quill@example.com", True),
    ("Dana Q.", "dquill@example.com", True),
    ("Dana Q", "dana.quinn@example.com", False),      # initial fits but the address isn't their surname
    ("Dina Q", "dana.quill@example.com", False),    # different first name
    ("Dana Quill", None, True),
    ("Dana Q", None, False),                              # no address to back the initial up
])
def test_name_ok_with_hidden_surname(matched, email, ok):
    assert fe.name_ok("Dana Quill", matched, email) is ok


def test_apollo_hidden_surname_second_source_on_catch_all(tools):
    calls, state = tools
    state["zb"]["dana.quill@acme.com"] = "catch-all"
    state["apollo"] = {"status": "found", "email": "dana.quill@acme.com", "email_status": "verified",
                       "name": "Dana Q", "organization": "Acme", "cached": False}
    out = fe.Lookup(fe.parse(["--name", "Dana Quill", "--company", "Acme", "--domain", "acme.com",
                              "--employer-type", "large_company", "--date", "Dec 20th", "--max-credits", "3",
                              "--format", "first.last", "--format-evidence", "3", "--mode", "full"])).run()
    assert out["email"] == "dana.quill@acme.com" and out["outcome"] == "apollo"
