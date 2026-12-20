import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import make_draft  # noqa: E402
from validate_draft import ASK_MANAGER, validate  # noqa: E402

CFG = {"first_name": "Alex", "last_name": "Kim", "gmail": "alex@gmail.com",
       "resume_tracks": {"DE": "x.pdf"}, "word_count_min": 100, "word_count_max": 190}


def good_spec(tmp_path):
    pdf = tmp_path / "r.pdf"
    pdf.write_bytes(b"%PDF-1.4 test")
    spec = make_draft.test_spec({**CFG, "first_name": "Alex"})
    return spec, pdf


def test_generated_test_draft_passes(tmp_path):
    spec, pdf = good_spec(tmp_path)
    d = spec["drafts"][0]
    errs, warns = validate(d, spec["role"], spec["company"], CFG, pdf)
    assert errs == [], errs


def test_catches_common_mistakes(tmp_path):
    spec, pdf = good_spec(tmp_path)
    d = dict(spec["drafts"][0])
    d["body"] = d["body"].replace("pipelines and", "pipelines — and").replace(
        "several sources", "8+ sources").replace("Best,", "Thanks,")
    d["to"] = "not-an-email"
    errs, _ = validate(d, spec["role"], spec["company"], CFG, tmp_path / "missing.pdf")
    joined = " | ".join(errs)
    for frag in ("dash", "numbers", "signature", "not a valid address", "attachment"):
        assert frag in joined, (frag, joined)


def test_wrong_role_title_fails(tmp_path):
    spec, pdf = good_spec(tmp_path)
    errs, _ = validate(spec["drafts"][0], "Senior Data Engineer", spec["company"], CFG, pdf)
    assert any("opening" in e for e in errs)


def test_manager_needs_manager_ask(tmp_path):
    spec, pdf = good_spec(tmp_path)
    d = {**spec["drafts"][0], "contact_type": "manager"}
    errs, _ = validate(d, spec["role"], spec["company"], CFG, pdf)
    assert any("ask line" in e for e in errs)
    d["body"] = d["body"].replace(
        "Would you be open to a quick chat about the opportunity?",
        "Would you be open to a quick chat about your team and the role?")
    assert ASK_MANAGER in d["body"]
    errs, _ = validate(d, spec["role"], spec["company"], CFG, pdf)
    assert errs == [], errs


def test_mime_has_attachment_and_plain_body(tmp_path):
    spec, pdf = good_spec(tmp_path)
    m = make_draft.build_mime(CFG, "x@y.com", "Data Engineer role at Acme", "Hi X,\n\nBody", pdf)
    parts = list(m.iter_attachments())
    assert len(parts) == 1 and parts[0].get_filename() == "Alex_Kim_Resume.pdf"
    assert m.get_body(("plain",)).get_content().startswith("Hi X,")
    assert m["Subject"] == "Data Engineer role at Acme"
