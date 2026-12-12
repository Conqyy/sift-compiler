"""Token definitions for Sift.

Every terminal of the grammar (see ``sift.grammar``) is a member of
``TokenType``. The scanner produces ``Token`` objects; the parser consumes them.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class TokenType(Enum):
    """Terminals of the Sift grammar. The value is the display form."""

    # Keywords (22 reserved words)
    ANALYSIS = "analysis"
    END = "end"
    LOAD = "load"
    FROM = "from"
    WITH = "with"
    LET = "let"
    KEEP = "keep"
    WHERE = "where"
    SORT = "sort"
    BY = "by"
    ASC = "asc"
    DESC = "desc"
    SHOW = "show"
    PLOT = "plot"
    BAR = "bar"
    LINE = "line"
    IF = "if"
    THEN = "then"
    OTHERWISE = "otherwise"
    DONE = "done"
    NUMBER_T = "number"
    TEXT_T = "text"

    # Literals and names
    ID = "id"
    NUMLIT = "numlit"
    STRLIT = "strlit"

    # Operators
    ASSIGN = "="
    RELOP = "relop"  # one of == != < > <= >= (the lexeme says which)
    PLUS = "+"
    MINUS = "-"
    STAR = "*"
    SLASH = "/"

    # Delimiters
    LPAREN = "("
    RPAREN = ")"
    COMMA = ","
    DOT = "."

    # End of input
    EOF = "$"

    @property
    def category(self) -> str:
        """Display type used in the Phase 1 token list (PDF 3.2)."""
        return _CATEGORY.get(self, "KEYWORD")


_CATEGORY: dict[TokenType, str] = {
    TokenType.ID: "IDENTIFIER",
    TokenType.NUMLIT: "NUMBER",
    TokenType.STRLIT: "TEXT",
    TokenType.ASSIGN: "OPERATOR",
    TokenType.RELOP: "OPERATOR",
    TokenType.PLUS: "OPERATOR",
    TokenType.MINUS: "OPERATOR",
    TokenType.STAR: "OPERATOR",
    TokenType.SLASH: "OPERATOR",
    TokenType.LPAREN: "DELIMITER",
    TokenType.RPAREN: "DELIMITER",
    TokenType.COMMA: "DELIMITER",
    TokenType.DOT: "DELIMITER",
    TokenType.EOF: "EOF",
}


@dataclass(frozen=True)
class Token:
    """One token produced by the scanner."""

    type: TokenType
    lexeme: str
    line: int
    # The spelling as typed. Names and keywords are lowercased in ``lexeme``
    # (Sift is case-insensitive); the parse tree and error messages show this.
    text: str = field(default="", compare=False)

    @property
    def written(self) -> str:
        return self.text or self.lexeme

    def __str__(self) -> str:
        """PDF format: <TYPE, line, lexeme>, e.g. <KEYWORD, 3, load>."""
        return f"<{self.type.category}, {self.line}, {self.lexeme}>"


# Reserved word (lowercase) -> its token type.
KEYWORDS: dict[str, TokenType] = {
    "analysis": TokenType.ANALYSIS,
    "end": TokenType.END,
    "load": TokenType.LOAD,
    "from": TokenType.FROM,
    "with": TokenType.WITH,
    "let": TokenType.LET,
    "keep": TokenType.KEEP,
    "where": TokenType.WHERE,
    "sort": TokenType.SORT,
    "by": TokenType.BY,
    "asc": TokenType.ASC,
    "desc": TokenType.DESC,
    "show": TokenType.SHOW,
    "plot": TokenType.PLOT,
    "bar": TokenType.BAR,
    "line": TokenType.LINE,
    "if": TokenType.IF,
    "then": TokenType.THEN,
    "otherwise": TokenType.OTHERWISE,
    "done": TokenType.DONE,
    "number": TokenType.NUMBER_T,
    "text": TokenType.TEXT_T,
}
