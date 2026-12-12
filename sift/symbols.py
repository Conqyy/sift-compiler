"""Phase 3: the symbol table, with global, block and column scopes.

Three kinds of scope (brief section 5.1):

* **Global scope**: tables made by ``load`` and variables made by ``let``
  at the top level of the program.
* **Block scope**: a ``let`` inside an ``if`` or ``otherwise`` body lives in
  that block's scope and is gone after the block's ``done``. Blocks nest, so
  the open scopes form a stack: global at the bottom, the innermost block on
  top. A name is looked up from the top of the stack down.
* **Column scope**: every table has its own small scope with its columns
  and their types, filled from the ``with (...)`` list. It is not on the
  stack; it is searched only where a column is expected (``keep``, ``sort``,
  ``plot`` and ``t.c`` in mean/sum/min/max).

Every entry stores the five fields the brief asks for: name, kind, type,
scope and declaration line. ``entries`` keeps every entry ever made, in
order, even after its block has closed, so the window can show the whole
table.
"""

from __future__ import annotations

import keyword
from dataclasses import dataclass, field

# Python names the generated code needs for itself. A Sift variable with one
# of these names gets another Python name (see ``python_name``).
PYTHON_RESERVED = frozenset(keyword.kwlist) | {"pd", "show", "plot", "len", "str"}


@dataclass(eq=False)
class Symbol:
    name: str          # lowercase, as stored by the scanner
    kind: str          # "table" | "column" | "variable"
    type: str | None   # "number" | "text" | "table"; None after an error
    scope: str         # "global", "block 1 (if, line 9)", or the table's name for a column
    line: int          # declaration line
    written: str = ""  # as typed, for messages
    depth: int = 0     # 0 = global, 1+ = block depth; columns use -1
    py_name: str = ""  # the name used in the generated Python (variables and tables)

    def row(self) -> dict[str, object]:
        """The five fields, as shown in the Symbols tab."""
        return {
            "Name": self.name,
            "Kind": self.kind,
            "Type": self.type or "unknown",
            "Scope": self.scope,
            "Line": self.line,
        }


@dataclass
class Scope:
    label: str
    depth: int
    entries: dict[str, Symbol] = field(default_factory=dict)


class SymbolTable:
    def __init__(self, program_names: set[str] | None = None) -> None:
        self.entries: list[Symbol] = []            # every entry, in declaration order
        self.stack: list[Scope] = [Scope("global", 0)]
        self.columns: dict[str, Scope] = {}        # table name -> its column scope
        self.closed: list[Symbol] = []             # entries of blocks that have ended
        self._program_names = program_names or set()

    # --- scopes -----------------------------------------------------------------

    @property
    def depth(self) -> int:
        return len(self.stack) - 1

    @property
    def current(self) -> Scope:
        return self.stack[-1]

    def open_block(self, what: str, line: int) -> None:
        depth = self.depth + 1
        self.stack.append(Scope(f"block {depth} ({what}, line {line})", depth))

    def close_block(self) -> None:
        scope = self.stack.pop()
        self.closed.extend(scope.entries.values())

    # --- declarations -----------------------------------------------------------

    def declare(self, name: str, kind: str, type_: str | None, line: int,
                written: str = "") -> Symbol:
        """Add a table or variable to the current scope.

        The caller checks ``in_current_scope`` first (same name twice in one
        scope is an error).
        """
        sym = Symbol(name, kind, type_, self.current.label, line, written or name, self.depth)
        sym.py_name = self.python_name(name)
        self.current.entries[name] = sym
        self.entries.append(sym)
        if kind == "table":
            self.columns[name] = Scope(name, -1)
        return sym

    def declare_column(self, table: str, name: str, type_: str, line: int,
                       written: str = "") -> Symbol:
        sym = Symbol(name, "column", type_, table, line, written or name, -1)
        self.columns[table].entries[name] = sym
        self.entries.append(sym)
        return sym

    def in_current_scope(self, name: str) -> Symbol | None:
        return self.current.entries.get(name)

    # --- lookup -----------------------------------------------------------------

    def lookup(self, name: str) -> Symbol | None:
        """A table or variable: innermost open scope first, global last."""
        for scope in reversed(self.stack):
            if name in scope.entries:
                return scope.entries[name]
        return None

    def lookup_column(self, table: str, name: str) -> Symbol | None:
        """A column of ``table``, looked up in that table's column scope only."""
        scope = self.columns.get(table)
        return scope.entries.get(name) if scope else None

    def closed_entry(self, name: str) -> Symbol | None:
        """The latest block entry called ``name`` whose block has ended."""
        for sym in reversed(self.closed):
            if sym.name == name:
                return sym
        return None

    # --- Python names -----------------------------------------------------------

    def python_name(self, name: str) -> str:
        """The name a table or variable gets in the generated Python.

        Normally the Sift name itself. It changes only when the plain name
        would break the Python: a Python keyword or a helper name
        (``class`` -> ``class_``), or a block variable that hides a visible
        variable of the same name (the second ``x`` -> ``x_2``), because
        Python has no block scope and would overwrite the outer one.
        """
        base = name + "_" if name in PYTHON_RESERVED else name
        visible = {s.py_name for scope in self.stack for s in scope.entries.values()}
        candidate, n = base, 1
        while candidate in visible or (candidate != name and candidate in self._program_names):
            n += 1
            candidate = f"{base}_{n}"
        return candidate

    def rows(self) -> list[dict[str, object]]:
        return [sym.row() for sym in self.entries]
