"""Phase 1: hand-written scanner for Sift.

No lexer generators. Python's ``re`` module is allowed.
"""

from __future__ import annotations

from .tokens import KEYWORDS, Token, TokenType  # noqa: F401  (used once implemented)


def scan(source: str) -> tuple[list[Token], dict[str, dict], list[str]]:
    """Scan ``source`` into tokens.

    Returns ``(tokens, symbol_table, errors)``:
      * ``tokens``: list of ``Token``, ending with one ``TokenType.EOF`` token.
      * ``symbol_table``: identifier name -> info (e.g. first line seen).
      * ``errors``: lexical error messages, each naming its line.
    """
    # TODO(phase 1): skip whitespace and '#' comments to end of line.
    # TODO(phase 1): identifiers / keywords (look up KEYWORDS, case rules per spec).
    # TODO(phase 1): number literals, string literals in double quotes (unterminated -> error).
    # TODO(phase 1): operators incl. two-char RELOPs (== != <= >=) before one-char ones.
    # TODO(phase 1): delimiters ( ) , .
    # TODO(phase 1): track line numbers; report illegal characters and keep scanning.
    # TODO(phase 1): append EOF token and fill the symbol table.
    raise NotImplementedError("Phase 1: scanner not implemented yet")
