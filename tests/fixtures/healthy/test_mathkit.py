"""Real tests: import the module, exercise edge cases, assert on results."""
import pytest

import mathkit


def test_add():
    assert mathkit.add(2, 3) == 5
    assert mathkit.add(-1, 1) == 0


def test_mul():
    assert mathkit.mul(4, 5) == 20
    assert mathkit.mul(0, 99) == 0


def test_fib_sequence():
    assert [mathkit.fib(i) for i in range(7)] == [0, 1, 1, 2, 3, 5, 8]


def test_fib_rejects_negative():
    with pytest.raises(ValueError):
        mathkit.fib(-1)
