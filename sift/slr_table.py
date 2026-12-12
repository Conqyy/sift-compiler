"""Phase 2: build the SLR(1) ACTION/GOTO table for the Sift grammar.

This is our own table generator (the brief allows the table to be made by a
tool; this is that tool). It works in three steps:

1. LR(0) items: an item is (production number, dot position).
   ``closure`` and ``goto`` are the textbook definitions.
2. ``canonical_collection`` builds every LR(0) state breadth-first from
   I0 = closure({S' -> . program}). A state's transitions are taken in the
   order their symbols first appear after the dot, so the state numbers are
   the same on every run.
3. ``build_tables`` fills ACTION and GOTO: shift on a terminal after the dot,
   reduce A -> alpha on every terminal in FOLLOW(A), accept on $ for
   S' -> program . , and GOTO for non-terminals. Any cell that gets two
   different actions is a conflict.

Run ``python -m sift.slr_table`` to rebuild the table, check it (83 states,
0 conflicts), and write ``sift/slr_table_data.py`` (loaded by the parser) and
``docs/phase2/action_goto.csv`` / ``.md``.
"""

from __future__ import annotations

import csv
import io
import sys
from pathlib import Path

from .first_follow import follow_sets
from .grammar import (
    END_MARKER, NONTERMINAL_ORDER, NONTERMINALS, PRODUCTIONS, START, TERMINAL_ORDER, display,
    production_text,
)

EXPECTED_STATES = 83

# An LR(0) item: (production number, dot position).
Item = tuple[int, int]
# Productions by number. The full grammar uses all 35; the expression
# automaton uses a subset (see sift/lr0_expr.py).
Grammar = dict[int, tuple[str, tuple[str, ...]]]

FULL_GRAMMAR: Grammar = dict(enumerate(PRODUCTIONS))


def after_dot(item: Item, grammar: Grammar) -> str | None:
    """The symbol right after the dot, or None if the dot is at the end."""
    prod, dot = item
    rhs = grammar[prod][1]
    return rhs[dot] if dot < len(rhs) else None


def closure(kernel: list[Item], grammar: Grammar) -> list[Item]:
    """CLOSURE: the kernel items, then B -> . gamma for every B right after a dot.

    Items keep the order in which they are added (kernel first), which fixes
    the order of the transitions and so the state numbers.
    """
    items = list(kernel)
    i = 0
    while i < len(items):
        sym = after_dot(items[i], grammar)
        if sym in NONTERMINALS:
            for prod, (lhs, _) in grammar.items():
                if lhs == sym and (prod, 0) not in items:
                    items.append((prod, 0))
        i += 1
    return items


def goto_kernel(items: list[Item], symbol: str, grammar: Grammar) -> list[Item]:
    """Kernel of GOTO(I, X): move the dot over X in every item that has X after the dot."""
    return [(p, d + 1) for p, d in items if after_dot((p, d), grammar) == symbol]


def goto(items: list[Item], symbol: str, grammar: Grammar) -> list[Item]:
    """GOTO(I, X) = CLOSURE of the moved items."""
    return closure(goto_kernel(items, symbol, grammar), grammar)


def canonical_collection(
    grammar: Grammar, start: int = 0
) -> tuple[list[list[Item]], dict[tuple[int, str], int]]:
    """All LR(0) states (each a closed item list) and the transitions between them.

    States are numbered in the order they are first created, breadth-first
    from I0; within a state, symbols are taken in the order they first appear
    after the dot.
    """
    states: list[list[Item]] = [closure([(start, 0)], grammar)]
    kernels: dict[frozenset[Item], int] = {frozenset([(start, 0)]): 0}
    transitions: dict[tuple[int, str], int] = {}
    i = 0
    while i < len(states):
        symbols = list(dict.fromkeys(
            s for s in (after_dot(it, grammar) for it in states[i]) if s is not None
        ))
        for sym in symbols:
            kernel = goto_kernel(states[i], sym, grammar)
            key = frozenset(kernel)
            if key not in kernels:
                kernels[key] = len(states)
                states.append(closure(kernel, grammar))
            transitions[(i, sym)] = kernels[key]
        i += 1
    return states, transitions


def item_text(item: Item, grammar: Grammar = FULL_GRAMMAR) -> str:
    """e.g. 'expr → expr . + term'."""
    prod, dot = item
    lhs, rhs = grammar[prod]
    body = [display(s) for s in rhs]
    body.insert(dot, ".")
    return f"{lhs} → {' '.join(body)}"


class TableConflict(Exception):
    pass


def build_tables() -> tuple[
    dict[int, dict[str, str]], dict[int, dict[str, int]], list[str], list[list[Item]]
]:
    """Return (ACTION, GOTO, conflicts, states).

    ACTION[state][terminal] is "s5" (shift, go to state 5), "r23" (reduce by
    production 23) or "acc". GOTO[state][non-terminal] is a state number.
    """
    states, transitions = canonical_collection(FULL_GRAMMAR)
    follow = follow_sets()
    action: dict[int, dict[str, str]] = {i: {} for i in range(len(states))}
    goto_table: dict[int, dict[str, int]] = {i: {} for i in range(len(states))}
    conflicts: list[str] = []

    def put(state: int, terminal: str, entry: str) -> None:
        old = action[state].get(terminal)
        if old is not None and old != entry:
            conflicts.append(f"state {state}, {display(terminal)}: {old} / {entry}")
        else:
            action[state][terminal] = entry

    for i, items in enumerate(states):
        for prod, dot in items:
            sym = after_dot((prod, dot), FULL_GRAMMAR)
            lhs = FULL_GRAMMAR[prod][0]
            if sym is None:                       # dot at the end: reduce or accept
                if lhs == START:
                    put(i, END_MARKER, "acc")
                else:
                    for t in follow[lhs]:
                        put(i, t, f"r{prod}")
            elif sym not in NONTERMINALS:         # terminal after the dot: shift
                put(i, sym, f"s{transitions[(i, sym)]}")
        for (src, sym), dst in transitions.items():
            if src == i and sym in NONTERMINALS:
                goto_table[i][sym] = dst
    return action, goto_table, conflicts, states


def check_tables() -> tuple[dict[int, dict[str, str]], dict[int, dict[str, int]], list[list[Item]]]:
    """Build the tables and fail loudly unless there are 83 states and no conflicts."""
    action, goto_table, conflicts, states = build_tables()
    if conflicts:
        raise TableConflict(f"{len(conflicts)} conflicts: " + "; ".join(conflicts))
    if len(states) != EXPECTED_STATES:
        raise TableConflict(f"expected {EXPECTED_STATES} states, got {len(states)}")
    return action, goto_table, states


# --- Output files -----------------------------------------------------------

GOTO_COLUMNS = NONTERMINAL_ORDER  # S' never appears in GOTO


def table_rows(action, goto_table) -> tuple[list[str], list[list[str]]]:
    header = ["State"] + [display(t) for t in TERMINAL_ORDER] + GOTO_COLUMNS
    rows = []
    for i in sorted(action):
        row = [str(i)]
        row += [action[i].get(t, "") for t in TERMINAL_ORDER]
        row += [str(goto_table[i][a]) if a in goto_table[i] else "" for a in GOTO_COLUMNS]
        rows.append(row)
    return header, rows


def data_module(action, goto_table) -> str:
    lines = [
        '"""SLR(1) ACTION/GOTO table for the Sift grammar.',
        "",
        "GENERATED by `python -m sift.slr_table` - do not edit by hand.",
        "ACTION[state][terminal] is 'sN' (shift to state N), 'rN' (reduce by",
        "production N) or 'acc'. GOTO[state][non-terminal] is a state number.",
        '"""',
        "",
        f"STATE_COUNT = {len(action)}",
        "",
        "ACTION = {",
    ]
    for i in sorted(action):
        cells = ", ".join(f"{t!r}: {action[i][t]!r}" for t in TERMINAL_ORDER if t in action[i])
        lines.append(f"    {i}: {{{cells}}},")
    lines += ["}", "", "GOTO = {"]
    for i in sorted(goto_table):
        cells = ", ".join(f"{a!r}: {goto_table[i][a]}" for a in GOTO_COLUMNS if a in goto_table[i])
        lines.append(f"    {i}: {{{cells}}},")
    lines += ["}", ""]
    return "\n".join(lines)


def markdown_table(action, goto_table, states) -> str:
    header, rows = table_rows(action, goto_table)
    esc = lambda c: c.replace("|", "\\|")  # noqa: E731
    out = [
        "# SLR(1) ACTION/GOTO table",
        "",
        "_Generated by `python -m sift.slr_table`._",
        "",
        f"{len(states)} states, 0 conflicts. ACTION entries: `sN` = shift and go to state N, "
        "`rN` = reduce by production N, `acc` = accept, empty = syntax error. GOTO entries are "
        "state numbers.",
        "",
        "## Productions",
        "",
    ]
    out += ["```"] + [f"{i:>2}  {production_text(i)}" for i in range(len(PRODUCTIONS))] + ["```"]
    out += ["", "## Table", "", "| " + " | ".join(esc(h) for h in header) + " |",
            "|" + "---|" * len(header)]
    out += ["| " + " | ".join(esc(c) for c in row) + " |" for row in rows]
    out += ["", "## States (LR(0) items)", ""]
    for i, items in enumerate(states):
        out.append(f"**I{i}**: " + "; ".join(f"`{item_text(it)}`" for it in items))
        out.append("")
    return "\n".join(out)


def main() -> int:
    action, goto_table, states = check_tables()
    root = Path(__file__).resolve().parents[1]
    (root / "sift" / "slr_table_data.py").write_text(
        data_module(action, goto_table), encoding="utf-8", newline="\n")
    docs = root / "docs" / "phase2"
    docs.mkdir(parents=True, exist_ok=True)
    header, rows = table_rows(action, goto_table)
    buf = io.StringIO()
    csv.writer(buf, lineterminator="\n").writerows([header] + rows)
    (docs / "action_goto.csv").write_text(buf.getvalue(), encoding="utf-8", newline="\n")
    (docs / "action_goto.md").write_text(
        markdown_table(action, goto_table, states), encoding="utf-8", newline="\n")
    print(f"{len(states)} states, 0 conflicts; wrote sift/slr_table_data.py, "
          "docs/phase2/action_goto.csv and action_goto.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
