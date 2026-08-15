"""mathkit — tiny arithmetic helpers (healthy fixture)."""


def add(a, b):
    return a + b


def mul(a, b):
    return a * b


def fib(n):
    if n < 0:
        raise ValueError("n must be >= 0")
    a, b = 0, 1
    for _ in range(n):
        a, b = b, a + b
    return a
