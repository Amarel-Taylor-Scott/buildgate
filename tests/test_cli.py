"""CLI smoke: exit codes + JSON schema. No judge (that needs a network)."""
import json

from buildgate.cli import main


def test_healthy_exits_zero(fixture_copy, capsys):
    assert main([fixture_copy("healthy")]) == 0
    out = capsys.readouterr().out
    assert "buildgate: PASS" in out
    assert "verify" in out and "monitor" in out


def test_tautological_exits_one(fixture_copy, capsys):
    assert main([fixture_copy("tautological")]) == 1
    out = capsys.readouterr().out
    assert "buildgate: FAIL" in out
    assert "non-trivial assertions" in out


def test_failing_exits_one(fixture_copy):
    assert main([fixture_copy("failing")]) == 1


def test_missing_dir_exits_two(tmp_path, capsys):
    assert main([str(tmp_path / "nope")]) == 2
    assert "not a directory" in capsys.readouterr().err


def test_json_output_schema(fixture_copy, capsys):
    assert main([fixture_copy("healthy"), "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["verdict"] == "pass"
    assert set(data["layers"]) == {"verify", "monitor", "judge", "secrets"}
    assert data["layers"]["judge"] is None
    assert data["layers"]["secrets"]["ok"] is True
    assert data["judge_skipped"] == "no judge_fn configured"


def test_json_output_on_failure(fixture_copy, capsys):
    assert main([fixture_copy("no_import"), "--json"]) == 1
    data = json.loads(capsys.readouterr().out)
    assert data["verdict"] == "fail"
    assert any("never imports" in r for r in data["reasons"])


def test_allow_no_tests_flag(fixture_copy):
    assert main([fixture_copy("no_tests")]) == 1
    assert main([fixture_copy("no_tests"), "--allow-no-tests"]) == 0


def test_min_asserts_flag(fixture_copy):
    assert main([fixture_copy("healthy"), "--min-asserts", "6"]) == 1


def test_require_readme_flag(fixture_copy):
    assert main([fixture_copy("unittest_style"), "--require-readme"]) == 1
    assert main([fixture_copy("healthy"), "--require-readme"]) == 0


def test_no_secrets_flag(fixture_copy, capsys):
    assert main([fixture_copy("healthy"), "--no-secrets", "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["layers"]["secrets"] is None
