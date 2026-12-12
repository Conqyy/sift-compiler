"""Phase 2: the table-driven SLR(1) shift-reduce parser (our own driver).

The parser reads the tokens from the Phase 1 scanner and the ACTION/GOTO
table from ``sift/slr_table_data.py`` (built by ``python -m sift.slr_table``).

It keeps two stacks that grow and shrink together:
  * ``states``: LR states, starting with state 0;
  * ``nodes``:  the parse-tree node for each grammar symbol on the stack, so
    ``nodes[i]`` is the symbol between ``states[i]`` and ``states[i + 1]``.

Each step looks up ACTION[top state][current terminal]:
  * ``sN``  shift: make a leaf for the token, push it and state N, read on;
  * ``rN``  reduce by production N (A -> X1 ... Xk): pop k nodes and k states,
            make a node A with the popped nodes as children, push it and
            GOTO[new top state][A];
  * ``acc`` accept: the input is a program;
  * empty   error: stop at the first syntax error.

Usage from the command line:
    python -m sift.parser examples/sample.sift
"""

from __future__ import annotations

import sys
from dataclasses import dataclass, field
from pathlib import Path

from .grammar import END_MARKER, PRODUCTIONS, TERMINAL_ORDER, display, production_text, terminal_of
from .slr_table_data import ACTION, GOTO
from .tokens import Token, TokenType

INPUT_SHOWN = 6  # terminals shown in the trace's Input column before "…"


@dataclass
class Node:
    """Parse-tree node. Leaves carry the token they were shifted from."""

    symbol: str
    children: list["Node"] = field(default_factory=list)
    token: Token | None = None


@dataclass(frozen=True)
class TraceRow:
    step: int
    stack: str
    input: str
    action: str


def parse(tokens: list[Token]) -> tuple[Node | None, list[TraceRow], str | None]:
    """Run the SLR(1) driver over ``tokens`` (which must end with the EOF token).

    Returns ``(tree, trace, error)``:
      * ``tree``: the ``program`` node on success, else ``None``;
      * ``trace``: one row per step (step, stack, input, action);
      * ``error``: the first syntax error message, or ``None``.
    """
    states: list[int] = [0]
    nodes: list[Node] = []
    trace: list[TraceRow] = []
    pos = 0
    before_token = list(states)  # the state stack when the current token was first seen

    while True:
        state = states[-1]
        token = tokens[pos]
        terminal = terminal_of(token)
        entry = ACTION[state].get(terminal)

        step = len(trace) + 1
        stack_text = stack_string(states, nodes)
        input_text = input_string(tokens, pos)

        if entry is None:                                   # error
            trace.append(TraceRow(step, stack_text, input_text, "error"))
            return None, trace, syntax_error(before_token, tokens, pos)

        if entry == "acc":                                  # accept
            trace.append(TraceRow(step, stack_text, input_text, "accept"))
            return nodes[0], trace, None

        number = int(entry[1:])
        if entry[0] == "s":                                 # shift
            trace.append(TraceRow(step, stack_text, input_text, f"shift {number}"))
            nodes.append(Node(terminal, token=token))
            states.append(number)
            pos += 1
            before_token = list(states)
        else:                                               # reduce
            lhs, rhs = PRODUCTIONS[number]
            trace.append(TraceRow(step, stack_text, input_text,
                                  f"reduce {number}: {production_text(number)}"))
            k = len(rhs)
            if k:
                children = nodes[-k:]
                del nodes[-k:]
                del states[-k:]
            else:
                children = [Node("ε")]                      # stmts -> ε
            nodes.append(Node(lhs, children))
            states.append(GOTO[states[-1]][lhs])


# --- Trace columns -------------------------------------------------------------

def stack_string(states: list[int], nodes: list[Node]) -> str:
    """States and symbols interleaved, e.g. '0 ANALYSIS 2 ID 4'."""
    parts = [str(states[0])]
    for node, state in zip(nodes, states[1:]):
        parts += [display(node.symbol), str(state)]
    return " ".join(parts)


def input_string(tokens: list[Token], pos: int) -> str:
    """The remaining terminals, e.g. 'LOAD ID FROM … $'."""
    rest = [display(terminal_of(t)) for t in tokens[pos:]]
    if len(rest) > INPUT_SHOWN + 1:
        rest = rest[:INPUT_SHOWN] + ["…", rest[-1]]
    return " ".join(rest)


# --- Syntax errors ---------------------------------------------------------------

_WORDS = {
    "ID": "a name",
    "NUMLIT": "a number",
    "STRLIT": "a text",
    "RELOP": "a comparison",
    END_MARKER: "the end of the program",
}


def terminal_words(terminal: str) -> str:
    """How a terminal is named in an error message."""
    if terminal in _WORDS:
        return _WORDS[terminal]
    if terminal in TokenType.__members__ and display(terminal) == terminal:
        return TokenType[terminal].value          # keyword, lowercase: 'where', 'number'
    return display(terminal)                      # symbol as typed: '(' '+' ','


def join_or(words: list[str]) -> str:
    """['a'] -> 'a'; ['a', 'b'] -> 'a or b'; ['a', 'b', 'c'] -> 'a, b or c'."""
    return words[0] if len(words) == 1 else ", ".join(words[:-1]) + " or " + words[-1]


def can_shift(states: list[int], terminal: str) -> bool:
    """Would ``terminal`` be shifted (or accepted) from this state stack?

    Runs the reduces the table asks for on a copy of the stack, then checks
    for a shift. SLR reduces on all of FOLLOW(A), which can include
    terminals that are not valid here; this check removes them.
    """
    stack = list(states)
    while True:
        entry = ACTION[stack[-1]].get(terminal)
        if entry is None:
            return False
        if entry == "acc" or entry[0] == "s":
            return True
        lhs, rhs = PRODUCTIONS[int(entry[1:])]
        if rhs:
            del stack[-len(rhs):]
        stack.append(GOTO[stack[-1]][lhs])


def expected_terminals(states: list[int]) -> list[str]:
    """Terminals that could come next, in table column order.

    ``states`` is the stack as it was when the bad token was first looked at
    (before any reduces it caused), so the list is the same for every
    terminal the user could have typed at that point.
    """
    return [t for t in TERMINAL_ORDER if can_shift(states, t)]


def syntax_error(states: list[int], tokens: list[Token], pos: int) -> str:
    """e.g. 'Line 4: I expected where, but found score.'

    The line is where the missing token should be: the line of the bad
    token, or of the token before it when the bad token starts a new line
    (a missing ')' at the end of line 4 is reported on line 4).
    """
    token = tokens[pos]
    expected = join_or([terminal_words(t) for t in expected_terminals(states)])
    found = "the end of the program" if token.type is TokenType.EOF else token.written
    line = tokens[pos - 1].line if pos > 0 else token.line
    return f"Line {line}: I expected {expected}, but found {found}."


# --- Tree as text ----------------------------------------------------------------

def leaf_text(node: Node) -> str:
    """'ID (students)', 'LOAD (load)', or just the symbol for '(' '+' ','."""
    if node.token is None:
        return node.symbol                          # ε
    shown = display(node.symbol)
    if shown != node.symbol:                        # punctuation: the symbol says it all
        return f"'{shown}'"
    return f"{node.symbol} ({node.token.written})"


def tree_lines(node: Node, depth: int = 0) -> list[str]:
    """The parse tree as indented text, two spaces per level."""
    pad = "  " * depth
    if not node.children:
        return [pad + leaf_text(node)]
    lines = [pad + node.symbol]
    for child in node.children:
        lines += tree_lines(child, depth + 1)
    return lines


def tree_text(node: Node) -> str:
    return "\n".join(tree_lines(node))


def trace_text(trace: list[TraceRow]) -> str:
    """The trace as an aligned text table."""
    header = ("Step", "Stack", "Input", "Action")
    rows = [(str(r.step), r.stack, r.input, r.action) for r in trace]
    widths = [max(len(row[i]) for row in rows + [header]) for i in range(3)]
    def fmt(row):
        return "  ".join(row[i].ljust(widths[i]) for i in range(3)) + "  " + row[3]
    return "\n".join([fmt(header), fmt(tuple("-" * w for w in widths) + ("------",))]
                     + [fmt(r) for r in rows])


def main(argv: list[str] | None = None) -> int:
    from .lexer import scan

    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1:
        print("usage: python -m sift.parser <file.sift>", file=sys.stderr)
        return 2
    sys.stdout.reconfigure(encoding="utf-8")
    tokens, _, lex_errors = scan(Path(args[0]).read_text(encoding="utf-8"))
    if lex_errors:
        print("Lexical errors, so the parser did not run:")
        for err in lex_errors:
            print(f"  {err}")
        return 1
    tree, trace, error = parse(tokens)
    print(trace_text(trace))
    print()
    if error:
        print(error)
        return 1
    print("Parsing successful")
    print()
    print(tree_text(tree))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
