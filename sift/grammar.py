"""The augmented Sift grammar (Phase 2).

``PRODUCTIONS[i]`` is production number ``i`` as written in the language
specification. Each entry is ``(lhs, rhs)`` where ``rhs`` is a tuple of grammar
symbols; an epsilon production has an empty tuple.

Terminal mapping (lexer -> grammar): every terminal is written with the name of
its ``TokenType`` (``"LOAD"``, ``"ID"``, ``"LPAREN"``, ``"PLUS"``, ...), so a
token's ``type.name`` is its grammar terminal. The one exception is the
lexer's end-of-input token ``TokenType.EOF``, which is the end marker ``"$"``.
``terminal_of`` is the only place that mapping is made.
"""

from __future__ import annotations

from .tokens import Token, TokenType

START = "S'"
END_MARKER = "$"  # in FOLLOW sets and the ACTION table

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

# Fixed column orders for tables, FIRST/FOLLOW listings and error messages.
TERMINAL_ORDER: list[str] = [t.name for t in TokenType if t is not TokenType.EOF] + [END_MARKER]
NONTERMINAL_ORDER: list[str] = list(dict.fromkeys(lhs for lhs, _ in PRODUCTIONS[1:]))

TERMINALS: frozenset[str] = frozenset(TERMINAL_ORDER)

# How a terminal is written in tables, traces and productions.
_SYMBOL_TEXT = {
    "ASSIGN": "=", "PLUS": "+", "MINUS": "-", "STAR": "*", "SLASH": "/",
    "LPAREN": "(", "RPAREN": ")", "COMMA": ",", "DOT": ".",
}


def terminal_of(token: Token) -> str:
    """The grammar terminal for a lexer token (the only lexer->grammar mapping)."""
    return END_MARKER if token.type is TokenType.EOF else token.type.name


def display(symbol: str) -> str:
    """``'LPAREN'`` -> ``'('``; keywords, ID, RELOP and non-terminals unchanged."""
    return _SYMBOL_TEXT.get(symbol, symbol)


def productions_for(nonterminal: str) -> list[int]:
    """Numbers of the productions whose left-hand side is ``nonterminal``."""
    return [i for i, (lhs, _) in enumerate(PRODUCTIONS) if lhs == nonterminal]


def production_text(index: int) -> str:
    """Production ``index`` as written in the brief, e.g. ``'expr → expr + term'``."""
    lhs, rhs = PRODUCTIONS[index]
    body = " ".join(display(s) for s in rhs) if rhs else "ε"
    return f"{lhs} → {body}"


def format_production(index: int) -> str:
    """Numbered form, e.g. ``'3 stmts → ε'``."""
    return f"{index} {production_text(index)}"
