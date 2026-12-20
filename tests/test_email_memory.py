"""Employment confirmation and email-format memory in find_email (every paid call mocked)."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import common as C  # noqa: E402
import find_email as fe  # noqa: E402
from test_find_email import run, sandbox, tools  # noqa: E402,F401  (fixtures)


def test_detect_pattern():
    assert fe.detect_pattern("jane.doe@acme.com", "Jane Doe") == "first.last"
    assert fe.detect_pattern("jdoe@acme.com", "Jane Doe") == "flast"
    assert fe.detect_pattern("j.doe@acme.com", "Jane Doe") == "f.last"
    assert fe.detect_pattern("jane_doe@acme.com", "Jane Doe") == "first_last"
    assert fe.detect_pattern("janed@acme.com", "Jane Doe") == "firstl"
    assert fe.detect_pattern("jane.d@acme.com", "Jane Doe") == "first.l"
    assert fe.detect_pattern("janedoe@acme.com", "Jane Doe") == "firstlast"
    assert fe.detect_pattern("jane@acme.com", "Jane Doe") == "first"
    assert fe.detect_pattern("doe@acme.com", "Jane Doe") == "last"
    assert fe.detect_pattern("jose.lopez@x.org", "José García-López") == "first.last"
    assert fe.detect_pattern("hello@acme.com", "Jane Doe") is None


def test_org_matches():
    assert fe.org_matches("Blossom", "Blossom Health")
    assert fe.org_matches("Blossom Health, Inc.", "Blossom Health")
    assert not fe.org_matches("Health Corp", "Blossom Health")
    assert not fe.org_matches("Acme", "Blossom Health")
    assert not fe.org_matches(None, "Blossom Health")


def test_apollo_match_confirms_employment(tools):
    _, state = tools
    state["apollo"] = {"status": "found", "email": "jane@acme.com", "email_status": "verified",
                       "name": "Jane Doe", "title": "Head of Engineering", "organization": "Acme Inc",
                       "cached": False}
    out = run()
    assert out["employment_confirmed"] is True
    assert out["apollo_title"] == "Head of Engineering"
    assert "Head of Engineering" in out["employment_evidence"][0]["detail"]


def test_apollo_other_org_does_not_confirm(tools):
    _, state = tools
    state["apollo"] = {"status": "found", "email": "jane@acme.com", "email_status": "verified",
                       "name": "Jane Doe", "title": "Engineer", "organization": "Globex", "cached": False}
    out = run()
    assert out["email"] == "jane@acme.com" and out["employment_confirmed"] is False


def test_hunter_sources_at_company_domain_confirm(tools):
    _, state = tools
    state["hunter_find"] = {"cached": False, "result": {"email": "jdoe@acme.com", "verification": "valid",
                                                        "name": "Jane Doe",
                                                        "sources": ["https://www.acme.com/team"]}}
    out = run(et="hospital_enterprise")
    assert out["employment_confirmed"] is True and out["employment_evidence"][0]["source"] == "hunter"


def test_hunter_sources_elsewhere_do_not_confirm(tools):
    _, state = tools
    state["hunter_find"] = {"cached": False, "result": {"email": "jdoe@acme.com", "verification": "valid",
                                                        "name": "Jane Doe",
                                                        "sources": ["https://someblog.com/post"]}}
    out = run(et="hospital_enterprise")
    assert out["email"] == "jdoe@acme.com" and out["employment_confirmed"] is False


def test_format_valid_confirms_employment(tools):
    _, state = tools
    state["zb"]["jane.doe@acme.com"] = "valid"
    out = run("--format", "first.last", "--format-evidence", "2")
    assert out["employment_confirmed"] is True


def test_accepted_addresses_are_learned_then_auto_applied(tools):
    calls, state = tools
    fe.learn_format("ann.lee@acme.com", "Ann Lee", "published")
    assert fe.known_format("acme.com") is None  # one example is not enough
    fe.learn_format("bo.chan@acme.com", "Bo Chan", "apollo")
    fe.learn_format("bo.chan@acme.com", "Bo Chan", "apollo")  # duplicates don't count twice
    assert fe.known_format("acme.com") == ("first.last", 2)
    state["zb"]["jane.doe@acme.com"] = "valid"
    out = run()
    assert out["outcome"] == "format_verified" and out["email"] == "jane.doe@acme.com"
    assert not any(c[0] in ("apollo", "hunter_find") for c in calls.log)  # before any paid finder
    data = json.loads((C.DATA / "email_formats.json").read_text(encoding="utf-8"))
    assert data["acme.com"]["example_count"] == 3
    assert {e["email"] for e in data["acme.com"]["examples"]} >= {"ann.lee@acme.com", "jane.doe@acme.com"}


def test_learned_format_catch_all_never_accepted(tools):
    calls, state = tools
    fe.learn_format("ann.lee@acme.com", "Ann Lee", "published")
    fe.learn_format("bo.chan@acme.com", "Bo Chan", "published")
    state["zb"]["jane.doe@acme.com"] = "catch-all"
    out = run(max_credits=1)
    assert out["email"] is None
    assert any(c["source"] == "format_memory" for c in out["unverified_candidates"])


def test_format_flag_overrides_memory(tools):
    calls, state = tools
    fe.learn_format("ann.lee@acme.com", "Ann Lee", "published")
    fe.learn_format("bo.chan@acme.com", "Bo Chan", "published")
    state["zb"]["jdoe@acme.com"] = "valid"
    out = run("--format", "flast", "--format-evidence", "2")
    assert out["email"] == "jdoe@acme.com"
    assert ("zb", "jane.doe@acme.com") not in calls.log


def test_published_and_finder_results_are_learned(tools):
    _, state = tools
    run("--published-email", "jane.doe@acme.com", max_credits=0)
    data = json.loads((C.DATA / "email_formats.json").read_text(encoding="utf-8"))
    assert data["acme.com"]["examples"][0]["source"] == "published"
