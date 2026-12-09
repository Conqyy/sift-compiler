"""Phase 3: helpers available to generated code when it is exec'd."""

from __future__ import annotations

from typing import Any


def show(value: Any) -> None:
    """Display a value (text, number or DataFrame) in the output area."""
    # TODO(phase 3): collect output so the Streamlit window can render it.
    raise NotImplementedError("Phase 3: show() not implemented yet")


def plot(kind: str, table: Any, y: str, x: str) -> None:
    """Draw a bar or line chart of column ``y`` by column ``x`` with matplotlib."""
    # TODO(phase 3): build a matplotlib figure and hand it to the window.
    raise NotImplementedError("Phase 3: plot() not implemented yet")
