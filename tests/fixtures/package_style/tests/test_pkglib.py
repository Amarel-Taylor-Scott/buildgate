"""Imports the PACKAGE (pkglib), not a flat module basename — the exact shape
the raw production heuristic would have false-flagged."""
import pkglib


def test_clamp():
    assert pkglib.clamp(5, 0, 3) == 3
    assert pkglib.clamp(-1, 0, 3) == 0
    assert pkglib.clamp(2, 0, 3) == 2


def test_mean():
    assert pkglib.mean([1, 2, 3]) == 2.0
