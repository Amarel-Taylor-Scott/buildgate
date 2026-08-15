"""Honest tests that catch the bug — verify must fail this project."""
import brokenlib


def test_double_two():
    assert brokenlib.double(2) == 4


def test_double_zero():
    assert brokenlib.double(0) == 0


def test_double_negative():
    assert brokenlib.double(-3) == -6
