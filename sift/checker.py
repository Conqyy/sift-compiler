"""Phase 3: scope and type checking on the parse tree."""

from __future__ import annotations

from .parser import Node


def check(tree: Node) -> list[str]:
    """Return semantic error messages (empty list if the program is valid)."""
    # TODO(phase 3): scopes - tables declared by `load`, variables by `let`;
    #   use before declaration, redeclaration, unknown columns (table.col, where/sort/plot).
    # TODO(phase 3): types - number / text / table; mean() needs a number column,
    #   arithmetic needs numbers ('+' with text concatenates), RELOP operands compatible.
    raise NotImplementedError("Phase 3: checker not implemented yet")
