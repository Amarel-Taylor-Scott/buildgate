"""Layer 1 — deterministic re-verification. The model's word is never trusted.

Ported from ``dev_loop/autopilot/autopilot.py::verify()``. The autopilot never
believed a builder model's claim that "tests pass": it re-ran everything itself.
This module is that check, extracted:

1. ``py_compile`` every ``*.py`` file in the project (no files at all is a fail),
2. if there are test files, run them: ``pytest -q`` first, falling back to
   ``unittest discover`` (pytest's stricter collection can reject valid
   unittest-style suites), or running each test file directly when pytest is
   not installed,
3. optionally require a README (the autopilot always did; here it is opt-in
   because buildgate gates arbitrary projects, not just its own scaffolds).

Everything is observed from subprocess exit codes — nothing is taken on faith.
"""

from __future__ import annotations

import glob
import os
import re
import subprocess
import sys
from dataclasses import dataclass

__all__ = ["VerifyResult", "verify"]

#: pytest exit code 5 means "no tests collected" — not a failure of the code
#: under test, so it is tolerated (the monitor layer is what complains about
#: missing/empty tests).
_PYTEST_OK_CODES = (0, 5)


@dataclass
class VerifyResult:
    """Outcome of the deterministic verification layer."""

    ok: bool
    reason: str
    py_files: int = 0
    test_files: int = 0
    tests_passed: int | None = None  # best-effort count parsed from runner output
    runner: str | None = None        # "pytest" | "unittest" | "direct" | None

    def to_dict(self) -> dict:
        return {
            "ok": self.ok,
            "reason": self.reason,
            "py_files": self.py_files,
            "test_files": self.test_files,
            "tests_passed": self.tests_passed,
            "runner": self.runner,
        }


def _python_files(d: str) -> list[str]:
    return [p for p in glob.glob(os.path.join(d, "**", "*.py"), recursive=True)
            if "__pycache__" not in p]


def _test_files(pyfiles: list[str]) -> list[str]:
    return [p for p in pyfiles if os.path.basename(p).startswith("test_")
            or os.sep + "tests" + os.sep in p]


def _has_pytest() -> bool:
    return subprocess.run([sys.executable, "-c", "import pytest"],
                          capture_output=True).returncode == 0


def _run_pytest(d: str, timeout: int) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-m", "pytest", "-q", d],
                          capture_output=True, text=True, timeout=timeout)


def _run_unittest(d: str, timeout: int) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-m", "unittest", "discover", "-s", d, "-p", "test_*.py"],
        capture_output=True, text=True, cwd=d, timeout=timeout)


def _parse_pytest_passed(out: str) -> int | None:
    m = re.search(r"(\d+) passed", out)
    return int(m.group(1)) if m else None


def _parse_unittest_ran(out: str) -> int | None:
    m = re.search(r"Ran (\d+) tests?", out)
    return int(m.group(1)) if m else None


def verify(project_dir: str, *, require_readme: bool = False,
           timeout: int = 300) -> VerifyResult:
    """Deterministically re-verify a project. Never trusts any prior claim.

    Args:
        project_dir: the project to verify.
        require_readme: also fail when no README.{md,rst} exists (the autopilot
            required one for every published repo; off by default here).
        timeout: per-test-run timeout in seconds.
    """
    d = project_dir
    pyfiles = _python_files(d)
    if not pyfiles:
        return VerifyResult(False, "no python files produced")

    for p in pyfiles:
        r = subprocess.run([sys.executable, "-m", "py_compile", p],
                           capture_output=True, text=True)
        if r.returncode != 0:
            return VerifyResult(
                False,
                f"py_compile failed: {os.path.basename(p)}: {r.stderr[:200]}",
                py_files=len(pyfiles))

    tests = _test_files(pyfiles)
    tests_passed: int | None = None
    runner: str | None = None
    if tests:
        if _has_pytest():
            runner = "pytest"
            r = _run_pytest(d, timeout)
            if r.returncode not in _PYTEST_OK_CODES:
                # pytest's stricter collection can reject valid unittest-style
                # tests; fall back before failing the build. Hardening over
                # the production port: a fallback that collects ZERO tests
                # does not count as passing (pre-3.12 unittest exits 0 on an
                # empty discovery, which would have masked the pytest failure).
                runner = "unittest"
                u = _run_unittest(d, timeout)
                ran = _parse_unittest_ran(u.stdout + u.stderr)
                if u.returncode != 0 or not ran:
                    return VerifyResult(
                        False,
                        "tests failed (pytest+unittest): "
                        f"{(r.stdout + r.stderr)[-260:]}",
                        py_files=len(pyfiles), test_files=len(tests),
                        runner=runner)
                tests_passed = ran
            else:
                tests_passed = _parse_pytest_passed(r.stdout)
        else:
            runner = "direct"
            ran = 0
            for t in tests:
                r = subprocess.run([sys.executable, t], capture_output=True,
                                   text=True, cwd=d, timeout=timeout)
                if r.returncode != 0:
                    return VerifyResult(
                        False,
                        f"test failed: {os.path.basename(t)}: "
                        f"{(r.stdout + r.stderr)[-200:]}",
                        py_files=len(pyfiles), test_files=len(tests),
                        runner=runner)
                ran += 1
            tests_passed = ran

    if require_readme:
        has_readme = any(os.path.exists(os.path.join(d, n))
                         for n in ("README.md", "README.rst", "readme.md"))
        if not has_readme:
            return VerifyResult(False, "no README", py_files=len(pyfiles),
                                test_files=len(tests), runner=runner)

    return VerifyResult(
        True, f"ok ({len(pyfiles)} py files, {len(tests)} test files)",
        py_files=len(pyfiles), test_files=len(tests),
        tests_passed=tests_passed, runner=runner)
