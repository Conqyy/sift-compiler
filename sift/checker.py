"""Phase 3: scope and type checking (our own code).

``check`` walks the AST (``sift/ast.py``) once, statement by statement, in
program order. It fills the symbol table (``sift/symbols.py``), works out the
type of every expression, and collects *every* error it finds; it does not
stop at the first one. An expression that already has an error gets the type
``None``, and nothing that uses it reports again, so one mistake gives one
message.

Scope checks (brief 5.1), marked ``# Scope`` below:
  * a name must be made before it is used;
  * the same name cannot be made twice in the same scope;
  * a table cannot be used before it is loaded.

Type rules (brief 5.2), marked ``# Rule 1`` ... ``# Rule 8`` below:
  1. 60 is a number, "hi" is text.
  2. let x = e gives x the type of e; a later x = e2 needs the same type.
  3. + - * / on two numbers gives a number.
  4. + with text on either side gives text; - * / on text is an error.
  5. mean, sum, min, max take t.c where c is a number column; the result is a number.
  6. count takes a table; the result is a number.
  7. a comparison needs two numbers, or two texts with == or !=.
  8. plot needs a number column for y; any column for x.

Usage from the command line:
    python -m sift.checker examples/sample_errors.sift
"""

from __future__ import annotations

import sys
from dataclasses import dataclass, field
from pathlib import Path

from . import ast as A
from .parser import Node
from .symbols import Symbol, SymbolTable

AGGREGATES = ("mean", "sum", "min", "max")
FUNCTIONS = AGGREGATES + ("count",)

NUMBER, TEXT, TABLE = "number", "text", "table"


@dataclass(frozen=True)
class CheckError:
    line: int
    message: str
    rule: str        # "scope", "Rule 1" ... "Rule 8", or "other"

    def __str__(self) -> str:
        return f"Line {self.line}: {self.message}"


@dataclass
class CheckResult:
    program: A.Program
    table: SymbolTable
    errors: list[CheckError] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors

    @property
    def messages(self) -> list[str]:
        return [str(e) for e in self.errors]


def a(type_: str | None) -> str:
    """'a number', 'text', 'a table': how a type reads in a sentence."""
    return {NUMBER: "a number", TEXT: "text", TABLE: "a table"}.get(type_ or "", "unknown")


def describe(e: A.Expr, side: str) -> str:
    """How an operand is named in a message: as written when it is short."""
    if isinstance(e, A.Name):
        return e.written
    if isinstance(e, (A.Num, A.Text)):
        return e.text
    if isinstance(e, A.Aggregate):
        return f"{e.func_written}({e.table_written}.{e.column_written})"
    if isinstance(e, A.Count):
        return f"{e.func_written}({e.arg_written})"
    return f"the {side} side"


class Checker:
    def __init__(self, program: A.Program) -> None:
        self.program = program
        self.table = SymbolTable(_all_names(program))
        self.errors: list[CheckError] = []
        # Top-level lets and loads by name -> first line, to tell "used before
        # it is made on line 7" apart from "never made".
        self.later_lets: dict[str, int] = {}
        self.later_loads: dict[str, int] = {}
        for s in program.body:
            if isinstance(s, A.Let):
                self.later_lets.setdefault(s.name, s.line)
            elif isinstance(s, A.Load):
                self.later_loads.setdefault(s.table, s.line)

    def error(self, line: int, message: str, rule: str) -> None:
        self.errors.append(CheckError(line, message, rule))

    # --- statements -------------------------------------------------------------

    def run(self) -> CheckResult:
        self.block(self.program.body)
        self.errors.sort(key=lambda e: e.line)   # stable: same-line errors keep their order
        return CheckResult(self.program, self.table, self.errors)

    def block(self, body: list[A.Stmt]) -> None:
        for stmt in body:
            getattr(self, "stmt_" + type(stmt).__name__.lower())(stmt)

    def stmt_load(self, s: A.Load) -> None:
        if self.table.depth > 0:
            self.error(s.line, f"load must be outside if blocks, so {s.written} is always loaded.", "scope")
            return
        # Scope: the same name cannot be made twice in the same scope.
        if self.duplicate(s.table, s.written, s.line):
            return
        s.symbol = self.table.declare(s.table, "table", TABLE, s.line, s.written)
        for col in s.columns:
            # Scope: a column cannot be listed twice in the same table's column scope.
            if self.table.lookup_column(s.table, col.name):
                self.error(col.line, f"{col.written} is listed twice in the with list of {s.written}.", "scope")
                continue
            self.table.declare_column(s.table, col.name, col.type, col.line, col.written)

    def stmt_let(self, s: A.Let) -> None:
        type_ = self.expr(s.value)
        if type_ == TABLE:
            self.error(s.line, f"{s.written} cannot hold a table. let works with numbers and text.", "Rule 2")
            type_ = None
        # Scope: the same name cannot be made twice in the same scope.
        if self.duplicate(s.name, s.written, s.line):
            return
        # Rule 2: let x = e gives x the type of e.
        s.symbol = self.table.declare(s.name, "variable", type_, s.line, s.written)

    def stmt_assign(self, s: A.Assign) -> None:
        type_ = self.expr(s.value)
        # Scope: a name must be made before it is used.
        sym = self.table.lookup(s.name)
        if sym is None:
            self.missing(s.name, s.written, s.line)
            return
        if sym.kind == "table":
            self.error(s.line, f"{s.written} is a table. Change a table with keep or sort.", "Rule 2")
            return
        s.symbol = sym
        # Rule 2: a later x = e2 needs e2 to have x's type.
        if type_ is not None and sym.type is not None and type_ != sym.type:
            self.error(s.line, f"{s.written} holds {a(sym.type)}, so it cannot be given {a(type_)}.", "Rule 2")

    def stmt_keep(self, s: A.Keep) -> None:
        table = self.table_ref(s.table, s.written, s.line, "keep")
        if table is None:
            return
        s.symbol = table
        # Rule 7, with t's columns looked up before the variables.
        self.cond(s.cond, keep=table)

    def stmt_sort(self, s: A.Sort) -> None:
        table = self.table_ref(s.table, s.written, s.line, "sort")
        if table is None:
            return
        s.symbol = table
        # Scope: c is looked up in t's columns only.
        self.column(table, s.column, s.column_written, s.line)

    def stmt_show(self, s: A.Show) -> None:
        self.expr(s.value)                    # any type can be shown, a table too

    def stmt_plot(self, s: A.Plot) -> None:
        table = self.table_ref(s.table, s.written, s.line, "plot")
        if table is None:
            return
        s.symbol = table
        # Scope: y and x are looked up in t's columns only.
        y = self.column(table, s.y, s.y_written, s.line)
        self.column(table, s.x, s.x_written, s.line)
        # Rule 8: plot needs a number column for y; any column is fine for x.
        if y is not None and y.type != NUMBER:
            self.error(s.line, f"plot needs a number column for y, but {s.y_written} is {a(y.type)}.", "Rule 8")

    def stmt_if(self, s: A.If) -> None:
        self.cond(s.cond)
        # Block scope: each body gets its own scope, closed at its done.
        self.table.open_block("if", s.line)
        self.block(s.then_body)
        self.table.close_block()
        if s.else_body is not None:
            self.table.open_block("otherwise", s.else_line or s.line)
            self.block(s.else_body)
            self.table.close_block()

    # --- conditions and expressions --------------------------------------------

    def cond(self, c: A.Cond, keep: Symbol | None = None) -> None:
        left = self.expr(c.left, keep)
        right = self.expr(c.right, keep)
        if left is None or right is None:
            return
        # Rule 7: two numbers, or two texts with == or !=.
        for e, t, side in ((c.left, left, "left"), (c.right, right, "right")):
            if t == TABLE:
                self.error(c.line, f"{describe(e, side)} is a table, so it cannot be compared.", "Rule 7")
                return
        if left == right == NUMBER:
            return
        if left == right == TEXT:
            if c.op not in ("==", "!="):
                self.error(c.line, f"text can only be compared with == or !=, not {c.op}.", "Rule 7")
            return
        self.error(c.line, f"{describe(c.left, 'left')} is {a(left)} and {describe(c.right, 'right')} "
                           f"is {a(right)}, so they cannot be compared.", "Rule 7")

    def expr(self, e: A.Expr, keep: Symbol | None = None) -> str | None:
        e.type = self._expr(e, keep)
        return e.type

    def _expr(self, e: A.Expr, keep: Symbol | None) -> str | None:
        if isinstance(e, A.Num):
            return NUMBER                                   # Rule 1: 60 is a number
        if isinstance(e, A.Text):
            return TEXT                                     # Rule 1: "hi" is text
        if isinstance(e, A.Paren):
            return self.expr(e.inner, keep)
        if isinstance(e, A.Name):
            return self.name(e, keep)
        if isinstance(e, A.BinOp):
            return self.binop(e, keep)
        if isinstance(e, A.Aggregate):
            return self.aggregate(e)
        if isinstance(e, A.Count):
            return self.count(e)
        raise TypeError(type(e).__name__)

    def name(self, e: A.Name, keep: Symbol | None) -> str | None:
        # Column scope: in keep t where ..., t's columns come first ...
        if keep is not None:
            col = self.table.lookup_column(keep.name, e.name)
            if col is not None:
                e.symbol, e.column_of = col, keep
                return col.type
        # ... then the variables (innermost block first, global last).
        sym = self.table.lookup(e.name)
        if sym is None:
            # Scope: a name must be made before it is used.
            self.missing(e.name, e.written, e.line, keep)
            return None
        e.symbol = sym
        return sym.type

    def binop(self, e: A.BinOp, keep: Symbol | None) -> str | None:
        left = self.expr(e.left, keep)
        right = self.expr(e.right, keep)
        if left is None or right is None:
            return None
        sides = ((e.left, left, "left"), (e.right, right, "right"))
        if e.op == "+":
            for side_expr, t, side in sides:
                if t == TABLE:
                    self.error(e.line, f"+ needs numbers or text on both sides, but "
                                       f"{describe(side_expr, side)} is a table.", "Rule 3")
                    return None
            if TEXT in (left, right):
                return TEXT                                 # Rule 4: + with text joins
            return NUMBER                                   # Rule 3: number + number
        for side_expr, t, side in sides:
            if t != NUMBER:
                # Rule 4: - * / on text is an error (Rule 3 for a table).
                rule = "Rule 4" if t == TEXT else "Rule 3"
                self.error(e.line, f"{e.op} needs numbers on both sides, but "
                                   f"{describe(side_expr, side)} is {a(t)}.", rule)
                return None
        return NUMBER                                       # Rule 3: - * / on numbers

    def aggregate(self, e: A.Aggregate) -> str | None:
        if e.func not in FUNCTIONS:
            self.error(e.line, f"{e.func_written} is not a function. Use mean, sum, min, max or count.", "other")
            return None
        if e.func == "count":
            # Rule 6: count takes a table, not a column.
            self.error(e.line, f"{e.func_written} takes a table, like {e.func_written}({e.table_written}), "
                               f"not a column.", "Rule 6")
            return None
        table = self.table_ref(e.table, e.table_written, e.line, e.func_written)
        if table is None:
            return None
        e.table_symbol = table
        col = self.column(table, e.column, e.column_written, e.line)
        if col is None:
            return None
        # Rule 5: mean, sum, min and max need a number column; the result is a number.
        if col.type != NUMBER:
            self.error(e.line, f"{e.func_written} needs a number column, but {e.column_written} is "
                               f"{a(col.type)}.", "Rule 5")
            return None
        return NUMBER

    def count(self, e: A.Count) -> str | None:
        if e.func not in FUNCTIONS:
            self.error(e.line, f"{e.func_written} is not a function. Use mean, sum, min, max or count.", "other")
            return None
        if e.func != "count":
            # Rule 5: mean, sum, min and max take a column t.c, not a whole table.
            self.error(e.line, f"{e.func_written} needs a column, written like "
                               f"{e.func_written}({e.arg_written}.column).", "Rule 5")
            return None
        # Rule 6: count takes a table; the result is a number.
        table = self.table_ref(e.arg, e.arg_written, e.line, e.func_written)
        if table is None:
            return None
        e.table_symbol = table
        return NUMBER

    # --- lookups that report ----------------------------------------------------

    def table_ref(self, name: str, written: str, line: int, user: str) -> Symbol | None:
        """A name that must be a loaded table (keep, sort, plot, count, t.c)."""
        sym = self.table.lookup(name)
        if sym is None:
            # Scope: a table cannot be used before it is loaded.
            later = self.later_loads.get(name)
            if later is not None and later > line:
                self.error(line, f"{written} is used before it is loaded on line {later}.", "scope")
            else:
                self.error(line, f"{written} was never loaded. Load it first with load.", "scope")
            return None
        if sym.kind != "table":
            if sym.type is not None:
                self.error(line, f"{user} needs a table, but {written} is {a(sym.type)}.", "scope")
            return None
        return sym

    def column(self, table: Symbol, name: str, written: str, line: int) -> Symbol | None:
        """A name looked up in ``table``'s columns only."""
        col = self.table.lookup_column(table.name, name)
        if col is None:
            self.error(line, f"{table.written} has no column called {written}.", "scope")
        return col

    def duplicate(self, name: str, written: str, line: int) -> bool:
        """Scope: the same name cannot be made twice in the same scope."""
        old = self.table.in_current_scope(name)
        if old is None:
            return False
        self.error(line, f"{written} is already made on line {old.line}.", "scope")
        return True

    def missing(self, name: str, written: str, line: int, keep: Symbol | None = None) -> None:
        """Scope: explain why a name is not visible here."""
        gone = self.table.closed_entry(name)
        later_let = self.later_lets.get(name)
        later_load = self.later_loads.get(name)
        if gone is not None and gone.line < line:
            self.error(line, f"{written} was made inside a block on line {gone.line} "
                             f"and is gone after its done.", "scope")
        elif later_load is not None and later_load > line:
            self.error(line, f"{written} is used before it is loaded on line {later_load}.", "scope")
        elif later_let is not None and later_let > line:
            self.error(line, f"{written} is used before it is made on line {later_let}.", "scope")
        elif keep is not None:
            self.error(line, f"{written} is not a column of {keep.written}.", "scope")
        else:
            self.error(line, f"{written} was never made. Make it first with let.", "scope")


def _all_names(program: A.Program) -> set[str]:
    """Every name the program declares (so a renamed Python name cannot clash)."""
    names: set[str] = set()

    def walk(body: list[A.Stmt]) -> None:
        for s in body:
            if isinstance(s, (A.Load, A.Let)):
                names.add(s.table if isinstance(s, A.Load) else s.name)
            elif isinstance(s, A.If):
                walk(s.then_body)
                walk(s.else_body or [])

    walk(program.body)
    return names


def check(tree: Node | A.Program) -> CheckResult:
    """Check a parse tree (or an AST already built from one).

    Returns the AST (now with types and symbols on its nodes), the symbol
    table, and every error found, in line order.
    """
    program = tree if isinstance(tree, A.Program) else A.build(tree)
    return Checker(program).run()


def main(argv: list[str] | None = None) -> int:
    from .lexer import scan
    from .parser import parse

    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1:
        print("usage: python -m sift.checker <file.sift>", file=sys.stderr)
        return 2
    sys.stdout.reconfigure(encoding="utf-8")
    tokens, _, lex_errors = scan(Path(args[0]).read_text(encoding="utf-8"))
    if lex_errors:
        print("Lexical errors, so the checker did not run.")
        return 1
    tree, _, syntax_error = parse(tokens)
    if syntax_error:
        print(f"Syntax error, so the checker did not run: {syntax_error}")
        return 1
    result = check(tree)
    print(f"{'Name':<14}{'Kind':<10}{'Type':<9}{'Scope':<28}Line")
    for sym in result.table.entries:
        r = sym.row()
        print(f"{r['Name']:<14}{r['Kind']:<10}{r['Type']:<9}{r['Scope']:<28}{r['Line']}")
    print()
    if result.ok:
        print("No type or scope errors")
        return 0
    for msg in result.messages:
        print(msg)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
