"""Phase 3: a small abstract syntax tree (AST) built from the Phase 2 parse tree.

The parse tree has a node for every grammar symbol (``stmts``, ``term``,
``factor``, brackets, commas ...). The checker and the code generator only
need the statements and expressions, so ``build`` walks the parse tree once
and keeps just those. Every AST node remembers its line.

The checker writes its findings onto the nodes (``type`` on expressions,
``symbol`` on names), and the code generator reads them back.

Names are stored in lowercase (``name``), the way the scanner stores them,
and also as typed (``written``) so error messages can show what the analyst
wrote.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .parser import Node

# --- Expressions ----------------------------------------------------------------


@dataclass(eq=False)
class Expr:
    line: int

    def __post_init__(self) -> None:
        self.type: str | None = None      # set by the checker: number / text / table / None


@dataclass(eq=False)
class Num(Expr):
    text: str                             # as written, e.g. "60" or "78.4"


@dataclass(eq=False)
class Text(Expr):
    text: str                             # with its quotes, e.g. '"Passed: "'

    @property
    def value(self) -> str:
        return self.text[1:-1]


@dataclass(eq=False)
class Name(Expr):
    name: str
    written: str

    def __post_init__(self) -> None:
        super().__post_init__()
        self.symbol: Any = None           # the Symbol the checker found
        self.column_of: Any = None        # the table Symbol, when the name is a column (keep only)


@dataclass(eq=False)
class BinOp(Expr):
    op: str                               # + - * /
    left: Expr
    right: Expr


@dataclass(eq=False)
class Aggregate(Expr):
    """mean / sum / min / max (t.c): production 32."""

    func: str
    func_written: str
    table: str
    table_written: str
    column: str
    column_written: str

    def __post_init__(self) -> None:
        super().__post_init__()
        self.table_symbol: Any = None


@dataclass(eq=False)
class Count(Expr):
    """count (t): production 33."""

    func: str
    func_written: str
    arg: str
    arg_written: str

    def __post_init__(self) -> None:
        super().__post_init__()
        self.table_symbol: Any = None


@dataclass(eq=False)
class Paren(Expr):
    inner: Expr


@dataclass(eq=False)
class Cond:
    line: int
    left: Expr
    op: str                               # == != < > <= >=
    right: Expr


# --- Statements -----------------------------------------------------------------


@dataclass(eq=False)
class Column:
    name: str
    written: str
    type: str                             # number / text
    line: int


@dataclass(eq=False)
class Stmt:
    line: int

    def __post_init__(self) -> None:
        self.symbol: Any = None           # Load/Let/Assign: the variable; Keep/Sort/Plot: the table


@dataclass(eq=False)
class Load(Stmt):
    table: str
    written: str
    file: str                             # the file name, without quotes
    columns: list[Column]


@dataclass(eq=False)
class Let(Stmt):
    name: str
    written: str
    value: Expr


@dataclass(eq=False)
class Assign(Stmt):
    name: str
    written: str
    value: Expr


@dataclass(eq=False)
class Keep(Stmt):
    table: str
    written: str
    cond: Cond


@dataclass(eq=False)
class Sort(Stmt):
    table: str
    written: str
    column: str
    column_written: str
    ascending: bool


@dataclass(eq=False)
class Show(Stmt):
    value: Expr


@dataclass(eq=False)
class Plot(Stmt):
    kind: str                             # bar / line
    table: str
    written: str
    y: str
    y_written: str
    x: str
    x_written: str


@dataclass(eq=False)
class If(Stmt):
    cond: Cond
    then_body: list[Stmt]
    else_body: list[Stmt] | None          # None when there is no otherwise
    else_line: int | None = None          # line of the otherwise keyword


@dataclass(eq=False)
class Program:
    name: str
    body: list[Stmt] = field(default_factory=list)


# --- Parse tree -> AST ----------------------------------------------------------


def _leaf(node: Node):
    assert node.token is not None, node.symbol
    return node.token


def _stmts(node: Node) -> list[Stmt]:
    """Flatten the left-recursive ``stmts -> stmts stmt | ε`` into a list."""
    out: list[Stmt] = []
    while node.symbol == "stmts" and len(node.children) == 2:
        out.append(_stmt(node.children[1]))
        node = node.children[0]
    out.reverse()
    return out


def _columns(node: Node) -> list[Column]:
    """``cols -> cols , col | col`` into a list of columns, in order."""
    out: list[Column] = []
    while node.symbol == "cols" and len(node.children) == 3:
        out.append(_column(node.children[2]))
        node = node.children[0]
    out.append(_column(node.children[0]))
    out.reverse()
    return out


def _column(node: Node) -> Column:
    ident = _leaf(node.children[0])
    type_token = _leaf(node.children[1].children[0])
    return Column(ident.lexeme, ident.written, type_token.lexeme, ident.line)


def _stmt(node: Node) -> Stmt:
    kids = node.children
    first = kids[0].symbol
    line = _leaf(kids[0]).line

    if first == "LOAD":            # LOAD ID FROM STRLIT WITH ( cols )
        table, file = _leaf(kids[1]), _leaf(kids[3])
        return Load(line, table.lexeme, table.written, file.lexeme[1:-1], _columns(kids[6]))
    if first == "LET":             # LET ID = expr
        name = _leaf(kids[1])
        return Let(line, name.lexeme, name.written, _expr(kids[3]))
    if first == "ID":              # ID = expr
        name = _leaf(kids[0])
        return Assign(line, name.lexeme, name.written, _expr(kids[2]))
    if first == "KEEP":            # KEEP ID WHERE cond
        table = _leaf(kids[1])
        return Keep(line, table.lexeme, table.written, _cond(kids[3]))
    if first == "SORT":            # SORT ID BY ID order
        table, column = _leaf(kids[1]), _leaf(kids[3])
        ascending = kids[4].children[0].symbol == "ASC"
        return Sort(line, table.lexeme, table.written, column.lexeme, column.written, ascending)
    if first == "SHOW":            # SHOW expr
        return Show(line, _expr(kids[1]))
    if first == "PLOT":            # PLOT kind ID ID BY ID
        kind = kids[1].children[0].symbol.lower()
        table, y, x = _leaf(kids[2]), _leaf(kids[3]), _leaf(kids[5])
        return Plot(line, kind, table.lexeme, table.written, y.lexeme, y.written, x.lexeme, x.written)
    if first == "IF":              # IF cond THEN stmts [OTHERWISE stmts] DONE
        cond = _cond(kids[1])
        if len(kids) == 5:
            return If(line, cond, _stmts(kids[3]), None)
        return If(line, cond, _stmts(kids[3]), _stmts(kids[5]), _leaf(kids[4]).line)
    raise ValueError(f"unknown statement starting with {first}")


def _cond(node: Node) -> Cond:     # expr RELOP expr
    op = _leaf(node.children[1])
    return Cond(op.line, _expr(node.children[0]), op.lexeme, _expr(node.children[2]))


def _expr(node: Node) -> Expr:
    kids = node.children
    if node.symbol in ("expr", "term"):
        if len(kids) == 1:                         # expr -> term, term -> factor
            return _expr(kids[0])
        op = _leaf(kids[1])                        # expr + term, term * factor, ...
        return BinOp(op.line, op.lexeme, _expr(kids[0]), _expr(kids[2]))

    # factor
    first = kids[0]
    if first.symbol == "LPAREN":                   # ( expr )
        return Paren(_leaf(first).line, _expr(kids[1]))
    token = _leaf(first)
    if first.symbol == "NUMLIT":
        return Num(token.line, token.lexeme)
    if first.symbol == "STRLIT":
        return Text(token.line, token.lexeme)
    if len(kids) == 1:                             # ID
        return Name(token.line, token.lexeme, token.written)
    if len(kids) == 6:                             # ID ( ID . ID )
        table, column = _leaf(kids[2]), _leaf(kids[4])
        return Aggregate(token.line, token.lexeme, token.written,
                         table.lexeme, table.written, column.lexeme, column.written)
    arg = _leaf(kids[2])                           # ID ( ID )
    return Count(token.line, token.lexeme, token.written, arg.lexeme, arg.written)


def build(tree: Node) -> Program:
    """The AST of a parsed program (``tree`` is the ``program`` node)."""
    kids = tree.children                           # ANALYSIS ID stmts END
    return Program(_leaf(kids[1]).written, _stmts(kids[2]))
