import pathlib
import shutil

import pytest

FIXTURES = pathlib.Path(__file__).parent / "fixtures"


@pytest.fixture
def fixture_copy(tmp_path):
    """Copy a named fixture project into tmp_path and return its path.

    Copies keep inner test runs (which create __pycache__, .pyc) out of the
    repo tree and isolated from each other.
    """
    counter = {"n": 0}

    def _copy(name: str) -> str:
        counter["n"] += 1
        src = FIXTURES / name
        dst = tmp_path / f"{name}-{counter['n']}"
        shutil.copytree(src, dst,
                        ignore=shutil.ignore_patterns("__pycache__"))
        return str(dst)
    return _copy
