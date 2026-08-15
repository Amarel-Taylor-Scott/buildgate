"""Layer 3 (judge) — cross-model veto; fail-closed is the point."""
import logging

import pytest

from buildgate import judge
from buildgate.judge import OllamaJudge, build_blob


def ok_judge(blob):
    return {"gamed": False, "implements_spec": True, "quality": 0.9,
            "reason": "solid"}


class Raising:
    """Judge stub that raises `fail_times` times, then returns `verdict`."""

    def __init__(self, fail_times, verdict=None):
        self.fail_times = fail_times
        self.calls = 0
        self.verdict = verdict or ok_judge("")

    def __call__(self, blob):
        self.calls += 1
        if self.calls <= self.fail_times:
            raise ConnectionError("engine down")
        return self.verdict


# -- verdict handling ----------------------------------------------------

def test_passing_verdict(fixture_copy):
    res = judge(fixture_copy("healthy"), ok_judge)
    assert res.ok
    assert res.verdict["quality"] == 0.9
    assert res.attempts == 1


def test_gamed_vetoed(fixture_copy):
    res = judge(fixture_copy("healthy"),
                lambda b: {"gamed": True, "implements_spec": True,
                           "quality": 0.9, "reason": "tests hardcode outputs"})
    assert not res.ok
    assert "tests hardcode outputs" in res.reason


def test_not_implementing_spec_vetoed(fixture_copy):
    res = judge(fixture_copy("healthy"),
                lambda b: {"gamed": False, "implements_spec": False,
                           "quality": 0.8, "reason": "does something else"})
    assert not res.ok


def test_low_quality_vetoed(fixture_copy):
    res = judge(fixture_copy("healthy"),
                lambda b: {"gamed": False, "implements_spec": True,
                           "quality": 0.2, "reason": "barely works"})
    assert not res.ok


def test_quality_at_threshold_passes(fixture_copy):
    # production rule is strict-less-than: quality == min_quality passes
    res = judge(fixture_copy("healthy"),
                lambda b: {"quality": 0.5, "reason": "adequate"})
    assert res.ok


def test_missing_fields_default_like_production(fixture_copy):
    # production: v.get("gamed") falsy, implements_spec default True,
    # float(v.get("quality", 1.0))
    res = judge(fixture_copy("healthy"), lambda b: {"reason": "sparse"})
    assert res.ok
    assert res.verdict == {"gamed": False, "implements_spec": True,
                           "quality": 1.0, "reason": "sparse"}


# -- THE production bug: judge failure must fail CLOSED ------------------

def test_raising_judge_fails_closed_by_default(fixture_copy):
    """Regression for the production incident: the source autopilot returned
    {"gamed": False, "implements_spec": True, "quality": 1.0} when the judge
    engine errored — an outage silently disabled the strictest layer and an
    unjudged build shipped. buildgate must FAIL instead."""
    stub = Raising(fail_times=99)
    res = judge(fixture_copy("healthy"), stub)
    assert not res.ok
    assert res.verdict is None
    assert "failing closed" in res.reason
    assert "engine down" in (res.error or "")


def test_retry_once_then_success(fixture_copy):
    stub = Raising(fail_times=1)
    res = judge(fixture_copy("healthy"), stub)
    assert res.ok
    assert res.attempts == 2
    assert stub.calls == 2


def test_retries_exhausted_counts_attempts(fixture_copy):
    stub = Raising(fail_times=99)
    res = judge(fixture_copy("healthy"), stub, retries=1)
    assert not res.ok
    assert res.attempts == 2  # initial + one retry
    assert stub.calls == 2


def test_zero_retries(fixture_copy):
    stub = Raising(fail_times=99)
    res = judge(fixture_copy("healthy"), stub, retries=0)
    assert not res.ok
    assert stub.calls == 1


def test_fail_open_is_explicit_and_loud(fixture_copy, caplog):
    stub = Raising(fail_times=99)
    with caplog.at_level(logging.WARNING, logger="buildgate.judge"):
        res = judge(fixture_copy("healthy"), stub, mode="fail_open")
    assert res.ok
    assert res.failed_open
    assert res.verdict is None
    assert any("PASSING WITHOUT a judge verdict" in r.message
               for r in caplog.records)


def test_fail_closed_never_sets_failed_open(fixture_copy):
    res = judge(fixture_copy("healthy"), Raising(fail_times=99))
    assert not res.failed_open


def test_non_mapping_return_fails_closed(fixture_copy):
    """Production's second quiet fail-open: unparseable judge output became {}
    and passed. A judge returning garbage must hit the fail-closed path."""
    res = judge(fixture_copy("healthy"), lambda b: "LGTM!")
    assert not res.ok
    assert "TypeError" in (res.error or "")


def test_invalid_mode_rejected(fixture_copy):
    with pytest.raises(ValueError):
        judge(fixture_copy("healthy"), ok_judge, mode="fail_sideways")


# -- blob building (exact production shape) ------------------------------

def test_blob_tests_first(tmp_path):
    d = tmp_path / "p"
    d.mkdir()
    (d / "aaa_module.py").write_text("A = 1\n")
    (d / "test_zzz.py").write_text("import aaa_module\nassert True\n")
    blob = build_blob(str(d))
    # test file leads despite sorting last alphabetically
    assert blob.index("### test_zzz.py") < blob.index("### aaa_module.py")


def test_blob_per_file_cap_and_budget(tmp_path):
    d = tmp_path / "p"
    d.mkdir()
    for i in range(4):
        (d / f"m{i}.py").write_text("#" + "x" * 6999 + "\n")
    blob = build_blob(str(d))
    # per-file cap: 5000 chars each; total budget: after 3 files (15000 chars
    # used > 14000) the 4th is skipped
    assert "### m0.py" in blob and "### m2.py" in blob
    assert "### m3.py" not in blob


def test_blob_includes_spec(fixture_copy):
    blob = build_blob(fixture_copy("healthy"), spec="mathkit — tiny helpers")
    assert blob.startswith("Spec: mathkit — tiny helpers")
    assert "### mathkit.py" in blob


def test_judge_fn_receives_blob(fixture_copy):
    seen = {}

    def spy(blob):
        seen["blob"] = blob
        return ok_judge(blob)

    judge(fixture_copy("healthy"), spy, spec="the spec")
    assert "Spec: the spec" in seen["blob"]
    assert "test_mathkit.py" in seen["blob"]


# -- OllamaJudge adapter (pure parts; no network) ------------------------

def test_ollama_native_endpoint_and_payload():
    j = OllamaJudge("glm-5.2:cloud")
    assert j._endpoint() == "http://localhost:11434/api/chat"
    p = j._payload("BLOB")
    assert p["stream"] is False
    assert p["options"] == {"temperature": 0.0}
    assert p["messages"][0]["role"] == "system"
    assert p["messages"][1]["content"] == "BLOB"


def test_ollama_openai_style_endpoint_and_payload():
    j = OllamaJudge("glm-5.2", base_url="https://ollama.com/v1", api_key="k")
    assert j._endpoint() == "https://ollama.com/v1/chat/completions"
    p = j._payload("BLOB")
    assert "stream" not in p
    assert p["temperature"] == 0.0
    assert j._headers()["Authorization"] == "Bearer k"


def test_ollama_no_key_no_auth_header():
    assert "Authorization" not in OllamaJudge("m")._headers()


def test_ollama_parse_extracts_json_from_chatter():
    v = OllamaJudge._parse(
        'Sure! Here is my audit:\n{"gamed": false, "implements_spec": true, '
        '"quality": 0.8, "reason": "fine"}\nHope that helps.')
    assert v["quality"] == 0.8


def test_ollama_parse_raises_on_garbage():
    # this raising (instead of returning {}) is what routes unparseable
    # output into the fail-closed path
    with pytest.raises(ValueError):
        OllamaJudge._parse("LGTM, ship it")


def test_ollama_content_both_shapes():
    native = {"message": {"content": "hi"}}
    openai = {"choices": [{"message": {"content": "yo"}}]}
    assert OllamaJudge._content(native) == "hi"
    assert OllamaJudge._content(openai) == "yo"


def test_result_to_dict_schema(fixture_copy):
    d = judge(fixture_copy("healthy"), ok_judge).to_dict()
    assert set(d) == {"ok", "reason", "verdict", "attempts", "error",
                      "failed_open"}
