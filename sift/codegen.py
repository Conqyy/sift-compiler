"""Phase 3: translate a checked parse tree into Python (pandas + matplotlib)."""

from __future__ import annotations

from .parser import Node


def generate(tree: Node) -> str:
    """Return Python source that uses pandas and the helpers in ``sift.runtime``."""
    # TODO(phase 3): load -> pd.read_csv(..., usecols/dtype); keep -> boolean filter;
    #   sort -> sort_values; count/mean -> len / .mean(); show -> runtime.show;
    #   plot -> runtime.plot; if/otherwise -> if/else.
    raise NotImplementedError("Phase 3: code generator not implemented yet")
