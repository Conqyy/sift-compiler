"""Phase 2: shift-reduce driver for the SLR(1) tables in ``sift.slr_table``."""

from __future__ import annotations

from dataclasses import dataclass, field

from .tokens import Token


@dataclass
class Node:
    """Parse-tree node. Leaves carry the token they were shifted from."""

    symbol: str
    children: list["Node"] = field(default_factory=list)
    token: Token | None = None


def parse(tokens: list[Token]) -> tuple[Node | None, list[str], str | None]:
    """Run the SLR(1) driver over ``tokens``.

    Returns ``(tree, trace, error)``:
      * ``tree``: root ``Node`` on accept, else ``None``.
      * ``trace``: one line per step (stack, remaining input, action).
      * ``error``: syntax error message naming the line and expected tokens, or ``None``.
    """
    # TODO(phase 2): build ACTION/GOTO once (slr_table.build_tables).
    # TODO(phase 2): state stack + node stack; shift / reduce / accept / error.
    # TODO(phase 2): on error, report line and the terminals ACTION allows in that state.
    raise NotImplementedError("Phase 2: parser not implemented yet")
