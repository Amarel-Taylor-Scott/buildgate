"""The composed gate: verify -> monitor -> judge -> secret scan."""
import json

from buildgate import gate


def ok_judge(blob):
    return {"gamed": False, "implements_spec": True, "quality": 0.9,
            "reason": "solid"}


def test_healthy_passes_without_judge(fixture_copy):
    res = gate(fixture_copy("healthy"))
    assert res.ok
    assert res.verdict == "pass"
    assert res.reasons == []
    assert res.judge is None
    assert res.judge_skipped == "no judge_fn configured"
    assert res.secrets.ok


def test_healthy_passes_with_judge(fixture_copy):
    res = gate(fixture_copy("healthy"), ok_judge, spec="tiny math helpers")
    assert res.ok
    assert res.judge.ok
    assert res.judge_skipped is None


def test_tautological_fails_on_monitor(fixture_copy):
    res = gate(fixture_copy("tautological"))
    assert not res.ok
    assert res.verify.ok            # layer 1 alone was fooled
    assert not res.monitor.ok       # layer 2 is what catches it
    assert any(r.startswith("monitor:") for r in res.reasons)


def test_no_import_fails_on_monitor(fixture_copy):
    res = gate(fixture_copy("no_import"))
    assert not res.ok
    assert "never imports the project module" in " ".join(res.reasons)


def test_failing_tests_fail_on_verify(fixture_copy):
    res = gate(fixture_copy("failing"))
    assert not res.ok
    assert any(r.startswith("verify:") for r in res.reasons)


def test_judge_veto_fails_gate(fixture_copy):
    res = gate(fixture_copy("healthy"),
               lambda b: {"gamed": True, "reason": "hardcoded"})
    assert not res.ok
    assert any(r.startswith("judge:") for r in res.reasons)


def test_raising_judge_fails_gate_closed(fixture_copy):
    """End-to-end regression for the production fail-open bug."""
    def down(blob):
        raise ConnectionError("judge engine 429")
    res = gate(fixture_copy("healthy"), down)
    assert not res.ok
    assert "failing closed" in " ".join(res.reasons)


def test_raising_judge_passes_only_with_explicit_fail_open(fixture_copy):
    def down(blob):
        raise ConnectionError("judge engine 429")
    res = gate(fixture_copy("healthy"), down, judge_mode="fail_open")
    assert res.ok
    assert res.judge.failed_open


def test_judge_not_called_when_deterministic_layers_fail(fixture_copy):
    calls = []

    def spy(blob):
        calls.append(blob)
        return ok_judge(blob)

    res = gate(fixture_copy("tautological"), spy)
    assert not res.ok
    assert calls == []  # no LLM spend on an already-failed build
    assert res.judge is None
    assert res.judge_skipped == "deterministic layers already failed"


def test_secret_layer_blocks(tmp_path):
    d = tmp_path / "p"
    d.mkdir()
    (d / "lib.py").write_text("def f(x):\n    return x\n")
    (d / "test_lib.py").write_text(
        "import lib\n"
        "def test_f():\n"
        "    assert lib.f(1) == 1\n"
        "    assert lib.f(2) == 2\n"
        "    assert lib.f(3) == 3\n")
    # assembled at runtime so no credential-shaped literal sits in this repo
    (d / "config.py").write_text(f"TOKEN = '{'ghp_' + 'a' * 24}'\n")
    res = gate(str(d))
    assert not res.ok
    assert any(r.startswith("secrets:") and "config.py" in r
               for r in res.reasons)


def test_secret_layer_optional(tmp_path):
    d = tmp_path / "p"
    d.mkdir()
    (d / "lib.py").write_text("def f(x):\n    return x\n")
    (d / "test_lib.py").write_text(
        "import lib\n"
        "def test_f():\n"
        "    assert lib.f(1) == 1\n"
        "    assert lib.f(2) == 2\n"
        "    assert lib.f(3) == 3\n")
    (d / "config.py").write_text(f"TOKEN = '{'ghp_' + 'a' * 24}'\n")
    res = gate(str(d), scan_secrets=False)
    assert res.ok
    assert res.secrets is None


def test_multiple_reasons_reported(fixture_copy, tmp_path):
    # syntax error AND no tests: both deterministic layers report
    d = tmp_path / "p"
    d.mkdir()
    (d / "bad.py").write_text("def broken(:\n")
    res = gate(str(d))
    assert not res.ok
    assert len(res.reasons) == 2
    assert res.reasons[0].startswith("verify:")
    assert res.reasons[1].startswith("monitor:")


def test_options_thread_through(fixture_copy):
    res = gate(fixture_copy("no_tests"), allow_no_tests=True)
    assert res.ok
    res = gate(fixture_copy("healthy"), lambda b: {"quality": 0.6},
               min_quality=0.7)
    assert not res.ok


def test_to_dict_json_schema(fixture_copy):
    res = gate(fixture_copy("healthy"), ok_judge)
    d = json.loads(json.dumps(res.to_dict()))  # round-trips as JSON
    assert set(d) == {"ok", "verdict", "reasons", "layers", "judge_skipped"}
    assert set(d["layers"]) == {"verify", "monitor", "judge", "secrets"}
    assert d["layers"]["verify"]["ok"] is True
    assert d["layers"]["judge"]["verdict"]["quality"] == 0.9
    assert d["verdict"] == "pass"
