"""Phase 2 tests: FIRST/FOLLOW, the LR(0)/SLR(1) tables, the driver and the window."""

from pathlib import Path

import pytest

from sift import slr_table_data
from sift.first_follow import EPSILON, first_sets, follow_sets
from sift.grammar import PRODUCTIONS, TERMINAL_ORDER
from sift.lexer import scan
from sift.lr0_expr import automaton
from sift.parser import Node, parse, tree_lines, tree_text
from sift.slr_table import build_tables, check_tables, data_module

ROOT = Path(__file__).resolve().parents[2]
PROGRAMS = Path(__file__).parent / "programs"

STMT_FOLLOW = {"END", "DONE", "OTHERWISE", "LOAD", "LET", "ID", "KEEP", "SORT", "SHOW", "PLOT", "IF"}


def run(name: str):
    tokens, _, errors = scan((PROGRAMS / name).read_text(encoding="utf-8"))
    assert errors == []
    return parse(tokens)


def run_source(source: str):
    tokens, _, errors = scan(source)
    assert errors == []
    return parse(tokens)


# --- FIRST / FOLLOW ---------------------------------------------------------------

def test_follow_sets_match_the_brief():
    follow = follow_sets()
    assert follow["program"] == follow["S'"] == {"$"}
    assert follow["stmts"] == follow["stmt"] == STMT_FOLLOW
    assert follow["order"] == STMT_FOLLOW
    assert follow["cols"] == follow["col"] == follow["type"] == {"COMMA", "RPAREN"}
    assert follow["kind"] == {"ID"}
    assert follow["cond"] == STMT_FOLLOW | {"THEN"}
    assert follow["expr"] == STMT_FOLLOW | {"THEN", "RELOP", "PLUS", "MINUS", "RPAREN"}
    assert follow["term"] == follow["factor"] == follow["expr"] | {"STAR", "SLASH"}


def test_first_sets():
    first = first_sets()
    assert first["program"] == {"ANALYSIS"}
    assert first["stmts"] == {"LOAD", "LET", "ID", "KEEP", "SORT", "SHOW", "PLOT", "IF", EPSILON}
    assert EPSILON not in first["stmt"]
    assert first["expr"] == first["term"] == first["factor"] == {"NUMLIT", "STRLIT", "ID", "LPAREN"}
    assert first["cond"] == first["expr"]


# --- Tables -----------------------------------------------------------------------

def test_expression_automaton_has_18_states():
    states, transitions = automaton()
    assert len(states) == 18
    assert transitions[(0, "expr")] == 1 and transitions[(0, "LPAREN")] == 7
    assert transitions[(12, "RPAREN")] == 17


def test_full_table_has_83_states_and_no_conflicts():
    action, goto, conflicts, states = build_tables()
    assert conflicts == []
    assert len(states) == 83
    check_tables()  # raises on a wrong count or any conflict


def test_stored_table_matches_the_generator():
    action, goto, _ = check_tables()
    assert slr_table_data.STATE_COUNT == 83
    assert slr_table_data.ACTION == action
    assert slr_table_data.GOTO == goto
    stored = (ROOT / "sift" / "slr_table_data.py").read_text(encoding="utf-8")
    assert stored.replace("\r\n", "\n") == data_module(action, goto)


def test_table_entries_use_the_brief_notation():
    for row in slr_table_data.ACTION.values():
        for terminal, entry in row.items():
            assert terminal in TERMINAL_ORDER
            assert entry == "acc" or (entry[0] in "sr" and entry[1:].isdigit())
    assert slr_table_data.ACTION[1] == {"$": "acc"}


# --- Programs ---------------------------------------------------------------------

@pytest.mark.parametrize("name, steps", [
    ("correct_1_sample.sift", 175),
    ("correct_2_all_statements.sift", 321),
    ("correct_3_minimal_and_edges.sift", 130),
])
def test_correct_programs_are_accepted(name, steps):
    tree, trace, error = run(name)
    assert error is None
    assert tree.symbol == "program"
    assert trace[-1].action == "accept"
    assert len(trace) == steps


@pytest.mark.parametrize("name, message", [
    ("error_1_missing_where.sift", "Line 4: I expected where, but found score."),
    ("error_2_missing_paren.sift", "Line 4: I expected ), but found show."),
])
def test_error_programs_give_exact_messages(name, message):
    tree, trace, error = run(name)
    assert tree is None
    assert error == message
    assert trace[-1].action == "error"


def test_all_statements_program_uses_every_production():
    _, trace, _ = run("correct_2_all_statements.sift")
    used = {int(r.action.split()[1].rstrip(":")) for r in trace if r.action.startswith("reduce")}
    assert used == set(range(1, len(PRODUCTIONS)))


@pytest.mark.parametrize("source, message", [
    ("", "Line 1: I expected analysis, but found the end of the program."),
    ("show 1\n", "Line 1: I expected analysis, but found show."),
    ("analysis a\n  show 1\n",
     "Line 2: I expected end, load, let, keep, sort, show, plot, if, a name, +, -, * or /, "
     "but found the end of the program."),
    ("analysis a\n  if 1 > 2\n    show 3\n  done\nend\n",
     "Line 2: I expected then, +, -, * or /, but found show."),
    ("analysis a\n  if 1 > 2 then\n    show 3\nend\n",
     "Line 3: I expected load, let, keep, sort, show, plot, if, otherwise, done, a name, +, -, * or /, "
     "but found end."),
    ("analysis a keep t x > 1 end", "Line 1: I expected where, but found x."),
    ("analysis a\n  Keep Students Score >= 60\nend\n", "Line 2: I expected where, but found Score."),
    ("analysis a\n  load t from x with (n text)\nend\n", "Line 2: I expected a text, but found x."),
    ("analysis a\n  plot pie t a by b\nend\n", "Line 2: I expected bar or line, but found pie."),
    ("analysis a\n  load t from \"f\" with (n int)\nend\n", "Line 2: I expected number or text, but found int."),
])
def test_syntax_error_messages(source, message):
    assert run_source(source)[2] == message


def test_expected_set_drops_slr_extras():
    """SLR's raw error state would also list then, ')' and 'a comparison' here."""
    from sift.parser import can_shift
    from sift.slr_table_data import ACTION
    tokens, _, _ = scan("analysis a show 1")
    _, trace, error = parse(tokens)
    raw = ACTION[int(trace[-1].stack.split()[-1])]
    assert {"THEN", "RPAREN", "RELOP"} <= raw.keys()   # what plain SLR would report
    assert "then" not in error and "comparison" not in error and ")" not in error
    assert can_shift([0], "ANALYSIS") and not can_shift([0], "END")


# --- Trace and tree ---------------------------------------------------------------

def test_tiny_program_trace_and_precedence():
    tree, trace, error = run_source("analysis t show 1 + 2 * 3 end")
    assert error is None and len(trace) == 22
    assert trace[0].stack == "0" and trace[0].action == "shift 2"
    assert trace[2].action == "reduce 3: stmts → ε"
    assert trace[16].action == "reduce 23: expr → expr + term"   # * reduced first (step 16)
    assert trace[15].action == "reduce 26: term → term * factor"
    assert trace[-1].stack == "0 program 1"
    show_expr = tree.children[2].children[1].children[1]
    assert show_expr.symbol == "expr" and [c.symbol for c in show_expr.children] == ["expr", "PLUS", "term"]


def test_input_column_is_cut_with_ellipsis():
    _, trace, _ = run("correct_1_sample.sift")
    assert trace[0].input.endswith("… $")
    assert trace[0].input == "ANALYSIS ID LOAD ID FROM STRLIT … $"


def test_sample_tree_root_and_nodes():
    tree, _, _ = run("correct_1_sample.sift")
    assert tree.symbol == "program"
    assert [c.symbol for c in tree.children] == ["ANALYSIS", "ID", "stmts", "END"]
    assert tree.children[1].token.lexeme == "grades"  # names are lowercased by the scanner
    assert tree.children[1].token.written == "Grades"  # ... but the tree shows them as typed
    lines = tree_lines(tree)
    assert lines[:3] == ["program", "  ANALYSIS (analysis)", "  ID (Grades)"]
    assert lines[-1] == "  END (end)"
    text = tree_text(tree)
    assert "ε" in text                       # the innermost stmts -> ε
    assert "STRLIT (\"students.csv\")" in text
    assert "ID (mean)" in text


def test_left_associativity():
    tree, _, _ = run_source("analysis t show 1 - 2 - 3 end")
    expr = tree.children[2].children[1].children[1]
    assert [c.symbol for c in expr.children] == ["expr", "MINUS", "term"]
    assert [c.symbol for c in expr.children[0].children] == ["expr", "MINUS", "term"]


def test_parser_cli(capsys):
    from sift.parser import main
    assert main([str(PROGRAMS / "correct_1_sample.sift")]) == 0
    assert "Parsing successful" in capsys.readouterr().out
    assert main([str(PROGRAMS / "error_1_missing_where.sift")]) == 1
    assert "Line 4: I expected where, but found score." in capsys.readouterr().out
    lex_error = ROOT / "tests" / "phase1" / "programs" / "error_1_symbols_text.sift"
    assert main([str(lex_error)]) == 1
    assert "the parser did not run" in capsys.readouterr().out


# --- Window -----------------------------------------------------------------------

def _window(source: str):
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30).run()
    at.text_area[0].input(source)
    at.button[0].click().run()
    assert not at.exception
    return at


def test_window_parse_tab_for_a_correct_program():
    at = _window((PROGRAMS / "correct_3_minimal_and_edges.sift").read_text(encoding="utf-8"))
    parse_tab, problems_tab = at.tabs[1], at.tabs[2]
    assert len(parse_tab.dataframe) == 1
    assert len(parse_tab.dataframe[0].value) == 130
    assert [s.value for s in parse_tab.success] == ["Parsing successful"]
    assert parse_tab.code[0].value.startswith("program\n  ANALYSIS (analysis)\n  ID (Edges)")
    # Phase 3 adds the checker and run lines after these two.
    assert [s.value for s in problems_tab.success][:2] == ["No lexical errors", "No syntax errors"]


def test_window_shows_the_syntax_error():
    at = _window((PROGRAMS / "error_1_missing_where.sift").read_text(encoding="utf-8"))
    message = "Line 4: I expected where, but found score."
    assert [e.value for e in at.tabs[2].error] == [message]
    assert [e.value for e in at.tabs[1].error] == [message]
    assert len(at.tabs[1].success) == 0


def test_window_does_not_parse_after_lexical_errors():
    lex_error = ROOT / "tests" / "phase1" / "programs" / "error_1_symbols_text.sift"
    at = _window(lex_error.read_text(encoding="utf-8"))
    assert len(at.tabs[1].dataframe) == 0
    assert "did not run" in at.tabs[1].info[0].value


def test_goto_diagram_draws_every_transition(tmp_path):
    from sift.lr0_expr import draw
    states, transitions = automaton()
    assert len(transitions) == 47
    draw(tmp_path / "goto.png")  # raises if any transition has no arrow
    assert (tmp_path / "goto.png").stat().st_size > 50_000
