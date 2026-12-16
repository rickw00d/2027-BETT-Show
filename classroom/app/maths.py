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

    def hint(self, lang="en"):
        translations = {
            "es": ("En el paso {n}, ¿hiciste la misma operación en ambos lados de {prev}?", "¿Cómo puedes despejar {x}?", "Comprueba la solución en la ecuación original."),
            "fr": ("À l’étape {n}, as-tu fait la même opération des deux côtés de {prev} ?", "Comment isoler {x} ?", "Vérifie ta solution dans l’équation de départ."),
            "de": ("Hast du in Schritt {n} auf beiden Seiten von {prev} dieselbe Rechenoperation ausgeführt?", "Wie kannst du {x} isolieren?", "Prüfe die Lösung in der ursprünglichen Gleichung."),
            "pt": ("No passo {n}, fizeste a mesma operação nos dois lados de {prev}?", "Como podes isolar {x}?", "Verifica a solução na equação original."),
            "ar": ("في الخطوة {n}، هل أجريت العملية نفسها على طرفي المعادلة {prev}؟", "كيف تعزل {x}؟", "تحقق من الحل بالتعويض في المعادلة الأصلية."),
            "hi": ("चरण {n} में क्या आपने {prev} के दोनों पक्षों पर एक ही संक्रिया की?", "{x} को अकेला कैसे करेंगे?", "मूल समीकरण में अपना उत्तर रखकर जाँचें।"),
            "ja": ("手順 {n} で {prev} の両辺に同じ操作をしましたか？", "{x} だけを片側に残すにはどうしますか？", "元の式に答えを代入して確かめましょう。"),
        }
        if lang in translations:
            template = translations[lang][0 if self.error else 1 if not self.finished else 2]
            return template.format(n=self.error, prev=self.previous, x=self.variable)
        if self.error:
            options = (
                f"Look at {self.previous}. Did you apply the same operation to both sides in step {self.error}?",
                f"请看 {self.previous}。第 {self.error} 步对等式两边做了相同的运算吗？",
                f"請看 {self.previous}。第 {self.error} 步對等式兩邊做了相同的運算嗎？")
        elif not self.finished:
            options = (f"How can you isolate {self.variable}?", f"怎样让 {self.variable} 单独在等式一边？",
                       f"怎樣讓 {self.variable} 單獨在等式一邊？")
        else:
            options = ("Check your answer by substituting it into the original equation.",
                       "把答案代回原方程检查。", "把答案代回原方程式檢查。")
        return options[{"zh-CN": 1, "zh-TW": 2}.get(lang, 0)]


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


def verify(result, lang):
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
                  hint=checked.hint(lang), encouragement="")
