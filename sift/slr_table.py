"""Phase 2: SLR(1) table construction for the grammar in ``sift.grammar``.

Built by hand-written code; no parser generators.
"""

from __future__ import annotations

from .grammar import END_MARKER, NONTERMINALS, PRODUCTIONS, START, TERMINALS  # noqa: F401

# An LR(0) item: (production number, dot position).
Item = tuple[int, int]

# ACTION[state][terminal] -> ("shift", state) | ("reduce", production) | ("accept",)
Action = tuple


def first_sets() -> dict[str, set[str]]:
    """FIRST set of every grammar symbol ("ε" marks nullable)."""
    # TODO(phase 2): fixed-point iteration over PRODUCTIONS.
    raise NotImplementedError("Phase 2: FIRST sets not implemented yet")


def follow_sets(first: dict[str, set[str]] | None = None) -> dict[str, set[str]]:
    """FOLLOW set of every nonterminal; FOLLOW(S') contains END_MARKER."""
    # TODO(phase 2): fixed-point iteration using FIRST.
    raise NotImplementedError("Phase 2: FOLLOW sets not implemented yet")


def closure(items: frozenset[Item]) -> frozenset[Item]:
    """LR(0) closure of a set of items."""
    # TODO(phase 2)
    raise NotImplementedError("Phase 2: closure not implemented yet")


def goto(items: frozenset[Item], symbol: str) -> frozenset[Item]:
    """LR(0) GOTO(items, symbol)."""
    # TODO(phase 2)
    raise NotImplementedError("Phase 2: goto not implemented yet")


def canonical_collection() -> tuple[list[frozenset[Item]], dict[tuple[int, str], int]]:
    """Canonical LR(0) item sets and the transitions between them."""
    # TODO(phase 2): start from closure({(0, 0)}).
    raise NotImplementedError("Phase 2: LR(0) item sets not implemented yet")


def build_tables() -> tuple[dict[int, dict[str, Action]], dict[int, dict[str, int]]]:
    """Return ``(ACTION, GOTO)``. Report any shift/reduce or reduce/reduce conflict."""
    # TODO(phase 2): reduce on FOLLOW(lhs); accept on item (0, 1) with END_MARKER.
    raise NotImplementedError("Phase 2: ACTION/GOTO tables not implemented yet")
