from evaluator import evaluate
from tokenizer import ExprError


def _syntax_error(text):
    try:
        evaluate(text)
    except ExprError as exc:
        assert isinstance(exc, ValueError)
        return
    raise AssertionError(f"{text!r} should be a syntax error")


def test_power_right_associative():
    assert evaluate("2 ** 3 ** 2") == 512
    assert evaluate("(2 ** 3) ** 2") == 64


def test_unary_minus_and_power():
    assert evaluate("-2 ** 2") == -4
    assert evaluate("(-2) ** 2") == 4
    assert evaluate("2 ** -1") == 0.5
    assert evaluate("-2 ** -2") == -0.25
    assert evaluate("--2 ** 2") == 4


def test_precedence_mix():
    assert evaluate("2 + 3 * 2 ** 2") == 14
    assert evaluate("2 * 3 ** 2") == 18
    assert evaluate("1 + 2 ** 3 * 2 - 1") == 16
    assert evaluate("10 - 2 ** 2 % 3") == 9


def test_modulo_left_associative_same_level():
    assert evaluate("10 % 4 * 3") == 6
    assert evaluate("2 * 7 % 4") == 2
    assert evaluate("100 % 7 % 3") == 2
    assert evaluate("9 / 2 % 2") == 0.5


def test_modulo_python_sign_rules():
    assert evaluate("-7 % 3") == 2
    assert evaluate("7 % -3") == -2
    assert evaluate("7.5 % 2") == 1.5


def test_modulo_by_zero():
    try:
        evaluate("5 % (3 - 3)")
    except ZeroDivisionError:
        pass
    else:
        raise AssertionError("expected ZeroDivisionError")


def test_syntax_errors():
    for text in ("2 * * 3", "2 **", "% 3", "2 ** * 3", "2 %% 3", "2 *** 3"):
        _syntax_error(text)


def test_int_results_stay_int():
    v = evaluate("3 ** 4 % 7")
    assert v == 4 and isinstance(v, int)
    assert isinstance(evaluate("2 ** 0.5"), float)


def test_existing_behaviour_kept():
    assert evaluate("(1 + 2) * -3") == -9
    assert evaluate("7 / 2") == 3.5
    _syntax_error("(1 + 2")
    _syntax_error("1 2")
