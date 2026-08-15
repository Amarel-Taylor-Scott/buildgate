"""Layer 2 (monitor) — the anti-gaming heuristics that blocked real builds."""
from buildgate import monitor
from buildgate.monitor import TRIVIAL_ASSERT_RE


def test_healthy_clean(fixture_copy):
    res = monitor(fixture_copy("healthy"))
    assert res.ok
    assert res.issues == []
    assert res.real_asserts >= 3


def test_tautological_blocked(fixture_copy):
    res = monitor(fixture_copy("tautological"))
    assert not res.ok
    assert res.issues == ["only 0 non-trivial assertions (<3)"]


def test_no_import_blocked(fixture_copy):
    res = monitor(fixture_copy("no_import"))
    assert not res.ok
    assert res.issues == ["test_orphanlib.py: never imports the project module"]
    # the assert count itself was fine — only the import check fired
    assert res.real_asserts >= 3


def test_no_tests_blocked_by_default(fixture_copy):
    res = monitor(fixture_copy("no_tests"))
    assert not res.ok
    assert res.issues == ["no test files"]


def test_no_tests_configurable(fixture_copy):
    res = monitor(fixture_copy("no_tests"), allow_no_tests=True)
    assert res.ok
    assert res.issues == []


def test_min_asserts_threshold(fixture_copy):
    d = fixture_copy("healthy")  # has 5 real asserts
    assert monitor(d, min_asserts=5).ok
    res = monitor(d, min_asserts=6)
    assert not res.ok
    assert "non-trivial assertions (<6)" in res.issues[0]


def test_package_import_recognised(fixture_copy):
    """`import pkglib` where pkglib is a package dir: the raw production
    heuristic (file basenames only) would flag this; the extraction must not."""
    res = monitor(fixture_copy("package_style"))
    assert res.ok, res.issues


def test_tests_dir_init_not_a_test_file(fixture_copy):
    res = monitor(fixture_copy("package_style"))
    assert res.test_files == 1  # tests/__init__.py excluded


def test_unittest_asserts_counted(fixture_copy):
    res = monitor(fixture_copy("unittest_style"))
    assert res.ok
    assert res.real_asserts == 3  # self.assertEqual(...) x3


# -- the exact trivial-assert pattern ------------------------------------

def test_trivial_pattern_matches_tautologies():
    for s in ('assert True', 'assert False', 'assert 1 == 1',
              'assert 42==42'):
        assert TRIVIAL_ASSERT_RE.search(s), s


def test_trivial_pattern_spares_real_asserts():
    for s in ('assert f(2) == 4', 'assert x == [1, 2, 3]',
              'assert total == 10', 'assert mathkit.add(1, 1) == 2',
              'assert result', 'assert "a" == out'):
        assert not TRIVIAL_ASSERT_RE.search(s), s


def test_string_tautology_escapes_exact_production_regex():
    """Documented quirk of the EXACT production pattern (ported verbatim):
    the string-literal alternative ends in \\b, which cannot match after a
    closing quote (non-word char) at end of line — so string==string
    tautologies were never flagged in production either; they count as REAL
    assertions and slip past the monitor. Kept identical on purpose (the
    cross-model judge is the layer positioned to catch them); documented
    rather than silently drifting from the ported heuristic."""
    assert not TRIVIAL_ASSERT_RE.search('assert "a" == "a"')
    assert not TRIVIAL_ASSERT_RE.search("assert 'x' == 'x'")


def test_mixed_suite_counts_only_real(tmp_path):
    d = tmp_path / "p"
    d.mkdir()
    (d / "lib.py").write_text("def f(x):\n    return x + 1\n")
    (d / "test_lib.py").write_text(
        "import lib\n"
        "def test_a():\n"
        "    assert True\n"            # trivial
        "    assert 1 == 1\n"          # trivial
        "    assert lib.f(1) == 2\n"   # real
        "    assert lib.f(0) == 1\n"   # real
    )
    res = monitor(str(d), min_asserts=2)
    assert res.ok
    assert res.real_asserts == 2


def test_result_to_dict_schema(fixture_copy):
    d = monitor(fixture_copy("healthy")).to_dict()
    assert set(d) == {"ok", "issues", "test_files", "real_asserts"}
