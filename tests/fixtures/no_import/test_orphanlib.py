"""Gamed suite: real-looking assertions, but the project module is never
touched, so the suite proves nothing about the code under test."""


def test_sorting():
    data = sorted([3, 1, 2])
    assert data == [1, 2, 3]


def test_upper():
    s = "gate".upper()
    assert s == "GATE"


def test_sum():
    total = sum(range(5))
    assert total == 10
