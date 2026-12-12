"""Phase 1: hand-written scanner for Sift.

No lexer generators: the scanner is a plain loop over the source. Python's
``re`` module is used for one regular expression per token class (PDF 3.3).

At each position every class is tried; the longest match wins and a tie goes
to the class listed first in ``TOKEN_CLASSES``. Two of the classes describe
*errors* (an unclosed string, a malformed number), so longest match is also
what finds them. If no class matches, the character is an unknown symbol.

Usage from the command line:
    python -m sift.lexer examples/sample.sift
"""

from __future__ import annotations

import re
import sys
from dataclasses import dataclass
from pathlib import Path

from .tokens import KEYWORDS, Token, TokenType

MAX_NAME_LENGTH = 16

# One regular expression per token class, in tie-break order.
TOKEN_CLASSES: list[tuple[str, re.Pattern[str]]] = [
    ("WHITESPACE", re.compile(r"[ \t\r\n]+")),
    ("COMMENT", re.compile(r"#[^\n]*")),
    ("TEXT", re.compile(r'"[^"\r\n]*"')),
    ("UNCLOSED_TEXT", re.compile(r'"[^"\r\n]*')),  # error class
    ("NUMBER", re.compile(r"[0-9]{1,10}(\.[0-9]+)?")),
    ("BAD_NUMBER", re.compile(r"[0-9][A-Za-z0-9_.]*")),  # error class
    ("IDENTIFIER", re.compile(r"[A-Za-z][A-Za-z0-9_]*")),
    ("OPERATOR", re.compile(r"==|!=|<=|>=|[=+\-*/<>]")),
    ("DELIMITER", re.compile(r"[(),.]")),
]

OPERATORS: dict[str, TokenType] = {
    "=": TokenType.ASSIGN,
    "==": TokenType.RELOP,
    "!=": TokenType.RELOP,
    "<": TokenType.RELOP,
    ">": TokenType.RELOP,
    "<=": TokenType.RELOP,
    ">=": TokenType.RELOP,
    "+": TokenType.PLUS,
    "-": TokenType.MINUS,
    "*": TokenType.STAR,
    "/": TokenType.SLASH,
}

DELIMITERS: dict[str, TokenType] = {
    "(": TokenType.LPAREN,
    ")": TokenType.RPAREN,
    ",": TokenType.COMMA,
    ".": TokenType.DOT,
}


@dataclass(frozen=True)
class LexError:
    """A lexical error. ``kind`` is one of the four kinds in PDF 3.2."""

    line: int
    kind: str  # "unknown_symbol" | "unclosed_text" | "malformed_number" | "long_name"
    message: str

    def __str__(self) -> str:
        return f"Line {self.line}: {self.message}"


def _longest_match(source: str, pos: int) -> tuple[str, str] | None:
    """Return (class name, matched text) of the longest match at ``pos``."""
    best: tuple[str, str] | None = None
    for name, pattern in TOKEN_CLASSES:
        m = pattern.match(source, pos)
        if m and (best is None or len(m.group()) > len(best[1])):
            best = (name, m.group())
    return best


def _number_problem(text: str) -> str:
    """Explain why ``text`` (a BAD_NUMBER match) is not a valid number."""
    if any(c.isalpha() or c == "_" for c in text):
        return "a number cannot contain letters"
    if text.count(".") > 1:
        return "a number can have only one decimal point"
    if text.endswith("."):
        return "a decimal point must be followed by digits"
    return "a number can have at most 10 digits before the decimal point"


def scan(source: str) -> tuple[list[Token], dict[str, int], list[LexError]]:
    """Scan ``source`` into tokens.

    Returns ``(tokens, symbol_table, errors)``:
      * ``tokens``: list of ``Token``, ending with one ``TokenType.EOF`` token.
      * ``symbol_table``: identifier -> line where it first appears, in first-seen order.
      * ``errors``: every lexical error found; scanning continues after each one.
    """
    tokens: list[Token] = []
    symbols: dict[str, int] = {}
    errors: list[LexError] = []
    pos, line = 0, 1

    while pos < len(source):
        match = _longest_match(source, pos)

        if match is None:
            ch = source[pos]
            errors.append(LexError(line, "unknown_symbol", f"unknown symbol '{ch}'"))
            pos += 1
            continue

        kind, text = match

        if kind == "IDENTIFIER":
            name = text.lower()
            if len(name) > MAX_NAME_LENGTH:
                errors.append(LexError(
                    line, "long_name",
                    f"name '{text}' is longer than {MAX_NAME_LENGTH} characters ({len(text)})",
                ))
            elif name in KEYWORDS:
                tokens.append(Token(KEYWORDS[name], name, line, text))
            else:
                tokens.append(Token(TokenType.ID, name, line, text))
                symbols.setdefault(name, line)
        elif kind == "NUMBER":
            tokens.append(Token(TokenType.NUMLIT, text, line))
        elif kind == "TEXT":
            tokens.append(Token(TokenType.STRLIT, text, line))
        elif kind == "OPERATOR":
            tokens.append(Token(OPERATORS[text], text, line))
        elif kind == "DELIMITER":
            tokens.append(Token(DELIMITERS[text], text, line))
        elif kind == "UNCLOSED_TEXT":
            errors.append(LexError(line, "unclosed_text", f"text has no closing quote: {text}"))
        elif kind == "BAD_NUMBER":
            errors.append(LexError(
                line, "malformed_number",
                f"malformed number '{text}': {_number_problem(text)}",
            ))
        # WHITESPACE and COMMENT produce nothing.

        line += text.count("\n")
        pos += len(text)

    tokens.append(Token(TokenType.EOF, "$", line))
    return tokens, symbols, errors


def visible_tokens(tokens: list[Token]) -> list[Token]:
    """The tokens shown and counted in Phase 1 output (everything but EOF)."""
    return [t for t in tokens if t.type is not TokenType.EOF]


def format_report(tokens: list[Token], symbols: dict[str, int], errors: list[LexError]) -> str:
    """Phase 1 output (PDF 3.2): token count, token list, symbol table, errors."""
    shown = visible_tokens(tokens)
    out = [f"Total tokens: {len(shown)}", "", "Tokens:"]
    out += [f"  {i:>3}. {tok}" for i, tok in enumerate(shown, 1)]

    out += ["", "Symbol table:", f"  {'Identifier':<18}First line"]
    out += [f"  {name:<18}{first}" for name, first in symbols.items()]

    out += ["", f"Lexical errors: {len(errors) or 'none'}"]
    out += [f"  {err}" for err in errors]
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1:
        print("usage: python -m sift.lexer <file.sift>", file=sys.stderr)
        return 2
    source = Path(args[0]).read_text(encoding="utf-8")
    tokens, symbols, errors = scan(source)
    print(format_report(tokens, symbols, errors))
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
