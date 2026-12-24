"""Check transcribed equations locally. Never evaluate input as Python or SymPy code."""
import ast
import re
from dataclasses import dataclass

from sympy import Rational, Symbol

X = Symbol("x")
PREFIX = re.compile(r"^(?:solve(?:\s+for\s+[a-z])?|解方程式?|求解)\s*[:：]?\s*", re.I)
OPS = str.maketrans("−×·÷＝（）", "-**/=()")


def expression(source, variable):
    """Bounded grammar for affine expressions with exact rational coefficients."""
    if not source or len(source) > 96 or not re.fullmatch(r"[0-9a-z.+*/() -]+", source):
        raise ValueError
    if re.search(r"\d{13}|\*\*|//|[a-z]{2}|\d\s+\d|/\s*\d+\s*[a-z(]", source):
        raise ValueError
    source = re.sub(r"(?<=[0-9)])\s*(?=[a-z(])", "*", source.strip())
    tree = ast.parse(source, mode="eval")
    if sum(1 for _ in ast.walk(tree)) > 48:
        raise ValueError

    def visit(node):
        if isinstance(node, ast.Name) and node.id == variable:
            return X
        if isinstance(node, ast.Constant):
            literal = ast.get_source_segment(source, node)
            if re.fullmatch(r"[0-9]+(?:\.[0-9]+)?", literal):
                return Rational(literal)
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            term = visit(node.operand)
            return -term if isinstance(node.op, ast.USub) else term
        if isinstance(node, ast.BinOp):
            a, b = visit(node.left), visit(node.right)
            if isinstance(node.op, ast.Add):
                return a + b
            if isinstance(node.op, ast.Sub):
                return a - b
            if isinstance(node.op, ast.Mult) and not (a.has(X) and b.has(X)):
                return a * b
            if isinstance(node.op, ast.Div) and not b.has(X) and b != 0:
                return a / b
        raise ValueError

    return visit(tree.body).expand()


@dataclass(frozen=True)
class Check:
    valid: list[bool]
    finished: bool
    correct: bool
    previous: str
    variable: str

    @property
    def error(self):
        return self.valid.index(False) + 1 if False in self.valid else None

    def hint(self):
        if self.error:
            return f"Look at {self.previous}. Did you apply the same operation to both sides in step {self.error}?"
        if not self.finished:
            return f"How can you isolate {self.variable}?"
        return "Check your answer by substituting it into the original equation."


def check(problem, working):
    """Compare adjacent solutions, separately substituting the final value into the original."""
    if not working or len(working) > 12:
        return None
    try:
        lines = [PREFIX.sub("", s.strip().lower().translate(OPS)).strip() for s in [problem, *working]]
        letters = set(re.findall("[a-z]", lines[0]))
        if len(letters) != 1:
            return None
        variable, = letters
        roots = []
        for line in lines:
            left, right = line.split("=")
            a, b = expression(left, variable), expression(right, variable)
            delta = a - b
            coeff = delta.coeff(X)
            if coeff == 0:
                return None
            roots.append(-delta.subs(X, 0) / coeff)
            if len(roots) == 1:
                original = delta
        valid = [a == b for a, b in zip(roots, roots[1:])]
        finished = (left.strip() == variable and not b.has(X)) or (right.strip() == variable and not a.has(X))
        correct = finished and original.subs(X, roots[-1]) == 0
        previous = lines[valid.index(False)] if False in valid else lines[-1]
        return Check(valid, finished, correct, previous, variable)
    except (SyntaxError, ValueError, TypeError, AttributeError, ArithmeticError, RecursionError):
        return None


def repeated_lines(working):
    """Flag adjacent repeats without discarding potentially intentional working."""
    lines = ["".join(str(s).translate(OPS).split()) for s in working]
    return [i + 1 for i in range(1, len(lines)) if lines[i] and lines[i] == lines[i-1]]


def verify(result):
    if not result.get("readable"):
        return
    steps = result.get("steps", [])
    working = [s.get("text", "") for s in steps]
    result["repeats"] = repeated_lines(working)
    checked = check(result.get("problem", ""), working)
    if not checked:
        result["verification"] = "unverified"
        return
    for step, ok in zip(steps, checked.valid):
        step.update(ok=ok, comment="")
    result.update(verification="sympy", first_error_step=checked.error,
                  final_answer_correct=checked.correct, finished=checked.finished,
                  hint=checked.hint(), encouragement="")
