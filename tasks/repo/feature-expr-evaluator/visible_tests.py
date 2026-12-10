from evaluator import evaluate


def test_power_basic():
    assert evaluate("2 ** 10") == 1024


def test_modulo_basic():
    assert evaluate("17 % 5") == 2
