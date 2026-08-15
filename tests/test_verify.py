"""Layer 1 (verify) — deterministic re-verification."""
import subprocess

import importlib

from buildgate import verify

# ``buildgate.verify`` the ATTRIBUTE is the re-exported function; fetch the
# real submodule for monkeypatching.
verify_mod = importlib.import_module("buildgate.verify")


def test_healthy_passes(fixture_copy):
    res = verify(fixture_copy("healthy"))
    assert res.ok
    assert res.py_files == 2
    assert res.test_files == 1
    assert res.runner == "pytest"
    assert res.tests_passed == 4  # counts come from re-running, not from claims


def test_failing_tests_fail(fixture_copy):
    res = verify(fixture_copy("failing"))
    assert not res.ok
    assert "tests failed" in res.reason


def test_syntax_error_fails(fixture_copy):
    res = verify(fixture_copy("syntax_error"))
    assert not res.ok
    assert "py_compile failed" in res.reason
    assert "badfile.py" in res.reason


def test_empty_dir_fails(tmp_path):
    res = verify(str(tmp_path))
    assert not res.ok
    assert res.reason == "no python files produced"


def test_no_tests_still_verifies(fixture_copy):
    # verify only re-runs what exists; the MONITOR is what complains about
    # missing tests (same split as production).
    res = verify(fixture_copy("no_tests"))
    assert res.ok
    assert res.test_files == 0


def test_require_readme(fixture_copy, tmp_path):
    assert verify(fixture_copy("healthy"), require_readme=True).ok
    d = tmp_path / "noreadme"
    d.mkdir()
    (d / "m.py").write_text("X = 1\n")
    res = verify(str(d), require_readme=True)
    assert not res.ok
    assert res.reason == "no README"


def test_package_style_passes(fixture_copy):
    res = verify(fixture_copy("package_style"))
    assert res.ok
    assert res.tests_passed == 2


def test_tautological_passes_verify_only(fixture_copy):
    # The whole reason layer 2 exists: gamed tests sail through layer 1.
    assert verify(fixture_copy("tautological")).ok


def test_direct_runner_when_pytest_missing(fixture_copy, monkeypatch):
    monkeypatch.setattr(verify_mod, "_has_pytest", lambda: False)
    res = verify(fixture_copy("healthy"))
    assert res.ok
    assert res.runner == "direct"
    assert res.tests_passed == 1  # one test file ran directly


def test_direct_runner_catches_failure(fixture_copy, monkeypatch, tmp_path):
    monkeypatch.setattr(verify_mod, "_has_pytest", lambda: False)
    d = tmp_path / "p"
    d.mkdir()
    (d / "m.py").write_text("def f():\n    return 1\n")
    (d / "test_m.py").write_text(
        "import m\nassert m.f() == 2, 'nope'\n")
    res = verify(str(d))
    assert not res.ok
    assert "test failed" in res.reason


def test_unittest_fallback_rescues_pytest_rejects(fixture_copy, monkeypatch):
    """pytest says no, unittest discover says yes -> verify passes (ported
    production behaviour)."""
    real_run = verify_mod._run_pytest
    monkeypatch.setattr(
        verify_mod, "_run_pytest",
        lambda d, t: subprocess.CompletedProcess([], 1, "forced pytest reject", ""))
    d = fixture_copy("unittest_style")
    res = verify(d)
    assert res.ok
    assert res.runner == "unittest"
    assert res.tests_passed == 3
    # sanity: the unmocked pytest path also passes this fixture
    monkeypatch.setattr(verify_mod, "_run_pytest", real_run)
    assert verify(d).ok


def test_zero_test_fallback_does_not_mask_failure(fixture_copy):
    """Hardening regression: the failing fixture's function-style tests are
    invisible to unittest discover ("Ran 0 tests"); that empty fallback must
    NOT convert the pytest failure into a pass."""
    res = verify(fixture_copy("failing"))
    assert not res.ok


def test_result_to_dict_schema(fixture_copy):
    d = verify(fixture_copy("healthy")).to_dict()
    assert set(d) == {"ok", "reason", "py_files", "test_files",
                      "tests_passed", "runner"}
    assert isinstance(d["ok"], bool)


def test_pycache_ignored(fixture_copy):
    import pathlib
    d = fixture_copy("healthy")
    pc = pathlib.Path(d) / "__pycache__"
    pc.mkdir()
    (pc / "junk.py").write_text("def broken(:\n")  # would fail py_compile
    assert verify(d).ok
