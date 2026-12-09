"""The augmented Sift grammar (Phase 2).

``PRODUCTIONS[i]`` is production number ``i`` as written in the language
specification. Each entry is ``(lhs, rhs)`` where ``rhs`` is a tuple of grammar
symbols; an epsilon production has an empty tuple. Terminals are written with
their ``TokenType`` names (``"LPAREN"``, ``"PLUS"``, ...), so a token's
``type.name`` can be looked up directly in the ACTION table.
"""

from __future__ import annotations

from .tokens import TokenType

START = "S'"
END_MARKER = TokenType.EOF.name  # "$" in FOLLOW sets and the ACTION table

PRODUCTIONS: list[tuple[str, tuple[str, ...]]] = [
    # 0
    ("S'", ("program",)),
    # 1
    ("program", ("ANALYSIS", "ID", "stmts", "END")),
    # 2-3
    ("stmts", ("stmts", "stmt")),
    ("stmts", ()),
    # 4-12
    ("stmt", ("LOAD", "ID", "FROM", "STRLIT", "WITH", "LPAREN", "cols", "RPAREN")),
    ("stmt", ("LET", "ID", "ASSIGN", "expr")),
    ("stmt", ("ID", "ASSIGN", "expr")),
    ("stmt", ("KEEP", "ID", "WHERE", "cond")),
    ("stmt", ("SORT", "ID", "BY", "ID", "order")),
    ("stmt", ("SHOW", "expr")),
    ("stmt", ("PLOT", "kind", "ID", "ID", "BY", "ID")),
    ("stmt", ("IF", "cond", "THEN", "stmts", "DONE")),
    ("stmt", ("IF", "cond", "THEN", "stmts", "OTHERWISE", "stmts", "DONE")),
    # 13-14
    ("cols", ("cols", "COMMA", "col")),
    ("cols", ("col",)),
    # 15
    ("col", ("ID", "type")),
    # 16-17
    ("type", ("NUMBER_T",)),
    ("type", ("TEXT_T",)),
    # 18-19
    ("order", ("ASC",)),
    ("order", ("DESC",)),
    # 20-21
    ("kind", ("BAR",)),
    ("kind", ("LINE",)),
    # 22
    ("cond", ("expr", "RELOP", "expr")),
    # 23-25
    ("expr", ("expr", "PLUS", "term")),
    ("expr", ("expr", "MINUS", "term")),
    ("expr", ("term",)),
    # 26-28
    ("term", ("term", "STAR", "factor")),
    ("term", ("term", "SLASH", "factor")),
    ("term", ("factor",)),
    # 29-34
    ("factor", ("NUMLIT",)),
    ("factor", ("STRLIT",)),
    ("factor", ("ID",)),
    ("factor", ("ID", "LPAREN", "ID", "DOT", "ID", "RPAREN")),
    ("factor", ("ID", "LPAREN", "ID", "RPAREN")),
    ("factor", ("LPAREN", "expr", "RPAREN")),
]

NONTERMINALS: frozenset[str] = frozenset(lhs for lhs, _ in PRODUCTIONS)

# Every TokenType is a terminal, including EOF ("$").
TERMINALS: frozenset[str] = frozenset(t.name for t in TokenType)


def productions_for(nonterminal: str) -> list[int]:
    """Numbers of the productions whose left-hand side is ``nonterminal``."""
    return [i for i, (lhs, _) in enumerate(PRODUCTIONS) if lhs == nonterminal]


def format_production(index: int) -> str:
    """Human-readable form of production ``index``, e.g. ``'3 stmts -> ε'``."""
    lhs, rhs = PRODUCTIONS[index]
    body = " ".join(rhs) if rhs else "ε"
    return f"{index} {lhs} -> {body}"
