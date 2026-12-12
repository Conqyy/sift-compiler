"""Phase 3: the whole compiler, phase by phase, for the window and the tests.

    scanner -> parser -> checker -> Python -> run

``compile_and_run`` runs the phases in that order and stops at the first
one that finds errors. ``Outcome.failed`` names that phase (or is ``None``
when everything worked), so the Problems tab can say where it stopped.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from . import ast as A
from .checker import CheckResult, check
from .codegen import generate_lines
from .lexer import LexError, scan
from .parser import Node, TraceRow, parse
from .runtime import DATA_DIR, RunResult, execute
from .tokens import Token

# Phase name -> how the Problems tab names it.
PHASES = {
    "scanner": "the scanner (lexical errors)",
    "parser": "the parser (syntax error)",
    "checker": "the checker (scope and type errors)",
    "run": "the run (the Python code stopped with an error)",
}


@dataclass
class Outcome:
    tokens: list[Token] = field(default_factory=list)
    lex_symbols: dict[str, int] = field(default_factory=dict)
    lex_errors: list[LexError] = field(default_factory=list)
    tree: Node | None = None
    trace: list[TraceRow] = field(default_factory=list)
    syntax_error: str | None = None
    check: CheckResult | None = None
    python: str | None = None
    line_map: list[int] = field(default_factory=list)
    run: RunResult | None = None
    failed: str | None = None          # "scanner" | "parser" | "checker" | "run" | None

    @property
    def parsed(self) -> tuple[Node | None, list[TraceRow], str | None] | None:
        """(tree, trace, error) as the Phase 2 window used it; None if the parser did not run."""
        if self.lex_errors:
            return None
        return self.tree, self.trace, self.syntax_error


def declared_types(program: A.Program) -> dict[str, dict[str, str]]:
    """file -> {column: type} for every load, so the run can check the CSV."""
    out: dict[str, dict[str, str]] = {}

    def walk(body: list[A.Stmt]) -> None:
        for s in body:
            if isinstance(s, A.Load):
                out.setdefault(s.file, {}).update({c.name: c.type for c in s.columns})
            elif isinstance(s, A.If):
                walk(s.then_body)
                walk(s.else_body or [])

    walk(program.body)
    return out


def compile_and_run(source: str, uploads: dict[str, bytes] | None = None,
                    data_dir: Path = DATA_DIR, run: bool = True) -> Outcome:
    out = Outcome()

    out.tokens, out.lex_symbols, out.lex_errors = scan(source)          # 1. scanner
    if out.lex_errors:
        out.failed = "scanner"
        return out

    out.tree, out.trace, out.syntax_error = parse(out.tokens)          # 2. parser
    if out.syntax_error:
        out.failed = "parser"
        return out

    out.check = check(out.tree)                                         # 3. checker
    if not out.check.ok:
        out.failed = "checker"
        return out

    lines = generate_lines(out.check.program)                           # 4. Python
    out.python = "\n".join(code for code, _ in lines)
    out.line_map = [line for _, line in lines]

    if run:                                                             # 5. run
        out.run = execute(out.python, out.line_map, uploads, data_dir,
                          declared_types(out.check.program))
        if out.run.error:
            out.failed = "run"
    return out
