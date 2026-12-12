"""Phase 3: translate a checked Sift program into Python (pandas + matplotlib).

Each statement becomes one or two lines of Python (brief 5.3):

    load t from "f.csv" with (a text, b number)  ->  t = pd.read_csv("f.csv", usecols=["a", "b"])
    let x = e / x = e                            ->  x = e
    keep t where c > 5                           ->  t = t[t["c"] > 5]
    sort t by c asc / desc                       ->  t = t.sort_values("c", ascending=True / False)
    show e                                       ->  show(e)
    plot bar t y by x                            ->  plot("bar", t, "y", "x")
    if c then ... otherwise ... done             ->  if c: / else:  (4 spaces, nested; pass if empty)
    count(t)                                     ->  len(t)
    mean(t.c) / sum / min / max                  ->  t["c"].mean() / .sum() / .min() / .max()
    a + b with text on either side               ->  str(a) + str(b)

The generator runs only on a program the checker accepted: it reads the
types (``Expr.type``) and symbols (``Name.symbol``) the checker left on the
AST, so it never has to guess whether + joins text or whether a name in
``keep`` is a column.

``generate`` returns the code; ``generate_lines`` also gives, for each line
of Python, the Sift line it came from, so a run-time error can be reported
on the right Sift line.
"""

from __future__ import annotations

import sys
from pathlib import Path

from . import ast as A

INDENT = "    "


def py_text(value: str) -> str:
    """A Python string literal in double quotes, e.g. "students.csv"."""
    return '"' + value.replace("\\", "\\\\") + '"'


def py_number(text: str) -> str:
    """Sift numbers as Python numbers. 007 is not valid Python, so it becomes 7."""
    if "." in text:
        return text
    return str(int(text))


def uses_column(e: A.Expr) -> bool:
    """True if the expression reads a column (only possible inside keep)."""
    if isinstance(e, A.Name):
        return e.column_of is not None
    if isinstance(e, A.BinOp):
        return uses_column(e.left) or uses_column(e.right)
    if isinstance(e, A.Paren):
        return uses_column(e.inner)
    return False


def expr(e: A.Expr) -> str:
    if isinstance(e, A.Num):
        return py_number(e.text)
    if isinstance(e, A.Text):
        return py_text(e.value)
    if isinstance(e, A.Name):
        if e.column_of is not None:                       # a column inside keep: t["c"]
            return f"{e.column_of.py_name}[{py_text(e.name)}]"
        return e.symbol.py_name
    if isinstance(e, A.Paren):
        return f"({expr(e.inner)})"
    if isinstance(e, A.Aggregate):
        return f"{e.table_symbol.py_name}[{py_text(e.column)}].{e.func}()"
    if isinstance(e, A.Count):
        return f"len({e.table_symbol.py_name})"
    if isinstance(e, A.BinOp):
        if e.type == "text":                              # + joins text: str(a) + str(b)
            return f"{as_text(e.left)} + {as_text(e.right)}"
        return f"{expr(e.left)} {e.op} {expr(e.right)}"
    raise TypeError(type(e).__name__)


def as_text(e: A.Expr) -> str:
    """One side of a text join. A column (inside keep) is a whole pandas
    column, and str() of a column would give its printout, so a column is
    turned into text value by value with .astype(str) instead."""
    if uses_column(e):
        code = expr(e)
        return f"{code}.astype(str)" if isinstance(e, A.Name) else f"({code}).astype(str)"
    return f"str({expr(e)})"


def cond(c: A.Cond) -> str:
    return f"{expr(c.left)} {c.op} {expr(c.right)}"


def statement(s: A.Stmt, depth: int, out: list[tuple[str, int]]) -> None:
    pad = INDENT * depth

    def emit(code: str, line: int = s.line) -> None:
        out.append((pad + code, line))

    if isinstance(s, A.Load):
        columns = ", ".join(py_text(c.name) for c in s.columns)
        emit(f"{s.symbol.py_name} = pd.read_csv({py_text(s.file)}, usecols=[{columns}])")
    elif isinstance(s, (A.Let, A.Assign)):
        emit(f"{s.symbol.py_name} = {expr(s.value)}")
    elif isinstance(s, A.Keep):
        t = s.symbol.py_name
        if uses_column(s.cond.left) or uses_column(s.cond.right):
            emit(f"{t} = {t}[{cond(s.cond)}]")
        else:
            # No column in the condition: it is one true/false value for the
            # whole table, so keep every row or none.
            emit(f"{t} = {t} if {cond(s.cond)} else {t}.head(0)")
    elif isinstance(s, A.Sort):
        t = s.symbol.py_name
        emit(f"{t} = {t}.sort_values({py_text(s.column)}, ascending={s.ascending})")
    elif isinstance(s, A.Show):
        emit(f"show({expr(s.value)})")
    elif isinstance(s, A.Plot):
        emit(f"plot({py_text(s.kind)}, {s.symbol.py_name}, {py_text(s.y)}, {py_text(s.x)})")
    elif isinstance(s, A.If):
        emit(f"if {cond(s.cond)}:")
        body(s.then_body, depth + 1, out, s.line)
        if s.else_body is not None:
            emit("else:", s.else_line or s.line)
            body(s.else_body, depth + 1, out, s.else_line or s.line)
    else:
        raise TypeError(type(s).__name__)


def body(stmts: list[A.Stmt], depth: int, out: list[tuple[str, int]], line: int) -> None:
    if not stmts:
        out.append((INDENT * depth + "pass", line))       # an empty block
    for s in stmts:
        statement(s, depth, out)


def generate_lines(program: A.Program) -> list[tuple[str, int]]:
    """(Python line, Sift line) for every line of the generated code."""
    out: list[tuple[str, int]] = []
    for s in program.body:
        statement(s, 0, out)
    return out


def generate(program: A.Program) -> str:
    """The Python code for a checked program, one statement per line."""
    return "\n".join(code for code, _ in generate_lines(program))


def main(argv: list[str] | None = None) -> int:
    from .checker import check
    from .lexer import scan
    from .parser import parse

    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1:
        print("usage: python -m sift.codegen <file.sift>", file=sys.stderr)
        return 2
    sys.stdout.reconfigure(encoding="utf-8")
    tokens, _, lex_errors = scan(Path(args[0]).read_text(encoding="utf-8"))
    tree, _, syntax_error = (None, None, None) if lex_errors else parse(tokens)
    if lex_errors or syntax_error:
        print("The program has lexical or syntax errors; run python -m sift.parser to see them.")
        return 1
    result = check(tree)
    if not result.ok:
        print("\n".join(result.messages))
        return 1
    print(generate(result.program))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
