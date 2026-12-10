"""Recursive-descent evaluator for arithmetic expressions."""
from tokenizer import ExprError, tokenize


class _Parser:
    def __init__(self, text):
        self.tokens = tokenize(text)
        self.i = 0

    def peek(self):
        return self.tokens[self.i]

    def take(self, value=None):
        tok = self.tokens[self.i]
        if value is not None and tok.value != value:
            raise ExprError(f"expected {value!r} at {tok.pos}")
        self.i += 1
        return tok

    def expr(self):
        value = self.term()
        while self.peek().kind == "op" and self.peek().value in "+-":
            if self.take().value == "+":
                value = value + self.term()
            else:
                value = value - self.term()
        return value

    def term(self):
        value = self.unary()
        while self.peek().kind == "op" and self.peek().value in "*/":
            if self.take().value == "*":
                value = value * self.unary()
            else:
                value = value / self.unary()
        return value

    def unary(self):
        if self.peek().kind == "op" and self.peek().value == "-":
            self.take()
            return -self.unary()
        return self.primary()

    def primary(self):
        tok = self.take()
        if tok.kind == "num":
            return tok.value
        if tok.kind == "op" and tok.value == "(":
            value = self.expr()
            self.take(")")
            return value
        raise ExprError(f"unexpected token {tok.value!r} at {tok.pos}")


def evaluate(text):
    """Evaluate an arithmetic expression string and return int or float."""
    p = _Parser(text)
    value = p.expr()
    if p.peek().kind != "end":
        raise ExprError(f"unexpected token {p.peek().value!r} at {p.peek().pos}")
    return value
