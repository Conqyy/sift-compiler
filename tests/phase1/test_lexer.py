"""Phase 1 tests: the scanner (sift.lexer) and the first window."""

from pathlib import Path

import pytest

from sift.lexer import format_report, scan, visible_tokens
from sift.tokens import Token, TokenType as T

ROOT = Path(__file__).resolve().parents[2]
PROGRAMS = Path(__file__).parent / "programs"


def lex(source):
    """Tokens without EOF, as (category, lexeme) pairs."""
    tokens, _, _ = scan(source)
    return [(t.type.category, t.lexeme) for t in visible_tokens(tokens)]


def kinds(source):
    _, _, errors = scan(source)
    return [(e.line, e.kind) for e in errors]


# --- The 5 test programs (token counts checked by hand, see docs/phase1/report.md) ---

PROGRAM_CASES = {
    "correct_1_sample.sift": (83, [], {
        "grades": 2, "students": 3, "name": 3, "score": 3, "hours": 3,
        "total": 4, "count": 4, "passed": 6, "avg": 7, "mean": 7,
    }),
    "correct_2_operators.sift": (106, [], {
        "prices": 2, "items": 3, "title": 3, "price": 3, "qty": 3,
        "total": 6, "sum": 6, "share": 7, "count": 7,
    }),
    "correct_3_case.sift": (64, [], {
        "weather_2026": 2, "readings": 3, "city": 3, "temp_c": 3, "rain_mm": 3,
        "hottest_city_tmp": 4, "max": 4, "rain_total_mm_26": 5, "sum": 5,
        "big_number": 6, "count": 8,
    }),
    "error_1_symbols_text.sift": (35, [
        (4, "unknown_symbol"), (5, "unclosed_text"),
        (6, "unknown_symbol"), (7, "unknown_symbol"),
    ], {
        "shop": 2, "sales": 3, "city": 3, "amount": 3, "fee": 4, "tag": 5, "rate": 7,
    }),
    "error_2_numbers_names.sift": (39, [
        (4, "malformed_number"), (5, "malformed_number"), (6, "malformed_number"),
        (7, "long_name"), (8, "malformed_number"),
    ], {
        "budget": 2, "costs": 3, "item": 3, "cost": 3, "version": 4,
        "limit": 5, "huge": 6, "mean": 7, "half": 8,
    }),
}


@pytest.mark.parametrize("filename", PROGRAM_CASES)
def test_program(filename):
    count, expected_errors, expected_symbols = PROGRAM_CASES[filename]
    tokens, symbols, errors = scan((PROGRAMS / filename).read_text(encoding="utf-8"))
    assert len(visible_tokens(tokens)) == count
    assert [(e.line, e.kind) for e in errors] == expected_errors
    assert symbols == expected_symbols
    assert list(symbols) == list(expected_symbols)  # first-seen order


def test_sample_program_matches_example_file():
    assert (PROGRAMS / "correct_1_sample.sift").read_text(encoding="utf-8") == (
        ROOT / "examples" / "sample.sift"
    ).read_text(encoding="utf-8")


def test_scanning_continues_after_errors():
    tokens, _, errors = scan((PROGRAMS / "error_1_symbols_text.sift").read_text(encoding="utf-8"))
    pairs = [(t.line, t.lexeme) for t in tokens]
    assert len(errors) == 4
    assert (4, "2") in pairs          # after '$'
    assert (6, "100") in pairs        # after '!'
    assert (7, "3") in pairs          # after '@'
    assert (8, '"done scanning"') in pairs
    assert tokens[-2].lexeme == "end"


def test_all_four_error_kinds_have_line_numbers():
    src = 'let a = $\nlet b = "open\nlet c = 3.4.5\nlet abcdefghijklmnopq = 1\n'
    tokens, _, errors = scan(src)
    assert [(e.line, e.kind) for e in errors] == [
        (1, "unknown_symbol"), (2, "unclosed_text"),
        (3, "malformed_number"), (4, "long_name"),
    ]
    assert str(errors[0]) == "Line 1: unknown symbol '$'"


# --- Keywords and identifiers ---

def test_keywords_are_case_insensitive():
    assert lex("LOAD Load load") == [("KEYWORD", "load")] * 3


def test_all_22_keywords():
    words = "analysis end load from with let keep where sort by asc desc show plot bar " \
            "line if then otherwise done number text"
    tokens, symbols, _ = scan(words)
    assert [t.type.category for t in visible_tokens(tokens)] == ["KEYWORD"] * 22
    assert tokens[-3].type is T.NUMBER_T and tokens[-2].type is T.TEXT_T
    assert symbols == {}


def test_identifiers_are_stored_lowercase():
    tokens, symbols, _ = scan("Students STUDENTS")
    assert [t.lexeme for t in visible_tokens(tokens)] == ["students", "students"]
    assert symbols == {"students": 1}


def test_identifier_with_digits_and_underscore():
    assert lex("temp_c2 x_1") == [("IDENTIFIER", "temp_c2"), ("IDENTIFIER", "x_1")]


def test_name_length_boundary():
    assert kinds("a" * 16) == []
    assert lex("a" * 16) == [("IDENTIFIER", "a" * 16)]
    assert kinds("a" * 17) == [(1, "long_name")]
    assert lex("a" * 17) == []


def test_identifier_cannot_start_with_underscore():
    assert kinds("_x") == [(1, "unknown_symbol")]
    assert lex("_x") == [("IDENTIFIER", "x")]


def test_function_names_are_identifiers():
    assert lex("mean count") == [("IDENTIFIER", "mean"), ("IDENTIFIER", "count")]


# --- Numbers ---

@pytest.mark.parametrize("text", ["0", "60", "78.4", "1234567890", "1234567890.25"])
def test_valid_numbers(text):
    assert lex(text) == [("NUMBER", text)]
    assert kinds(text) == []


@pytest.mark.parametrize("text", ["3.4.5", "12abc", "12345678901", "7.", "1_000"])
def test_malformed_numbers(text):
    assert kinds(text) == [(1, "malformed_number")]
    assert lex(text) == []


# --- Text, operators, delimiters, comments ---

def test_text_keeps_quotes_and_case():
    assert lex('"Hello, World!"') == [("TEXT", '"Hello, World!"')]


def test_text_cannot_span_lines():
    tokens, _, errors = scan('show "abc\nend')
    assert [(e.line, e.kind) for e in errors] == [(1, "unclosed_text")]
    assert tokens[1].lexeme == "end" and tokens[1].line == 2


def test_operators_longest_match():
    assert lex("== != <= >= < > = + - * /") == [("OPERATOR", op) for op in
                                                  "== != <= >= < > = + - * /".split()]
    toks, _, _ = scan(">= =")
    assert [t.type for t in toks] == [T.RELOP, T.ASSIGN, T.EOF]


def test_operators_without_spaces():
    assert lex("a>=60") == [("IDENTIFIER", "a"), ("OPERATOR", ">="), ("NUMBER", "60")]
    assert lex("x=-1") == [("IDENTIFIER", "x"), ("OPERATOR", "="),
                           ("OPERATOR", "-"), ("NUMBER", "1")]


def test_column_reference():
    assert lex("students.score") == [
        ("IDENTIFIER", "students"), ("DELIMITER", "."), ("IDENTIFIER", "score"),
    ]


def test_lone_bang_is_unknown_symbol():
    assert kinds("a ! b") == [(1, "unknown_symbol")]


def test_comments_are_skipped():
    assert lex("# whole line\nshow x # trailing\n") == [("KEYWORD", "show"), ("IDENTIFIER", "x")]


def test_hash_inside_text_is_not_a_comment():
    assert lex('"#1 class"') == [("TEXT", '"#1 class"')]


def test_line_numbers_across_blank_lines_and_comments():
    tokens, _, _ = scan("# c\n\nanalysis A\n\r\n  # c\nend\n")
    assert [(t.lexeme, t.line) for t in tokens] == [("analysis", 3), ("a", 3), ("end", 6), ("$", 7)]


def test_windows_line_endings():
    tokens, _, errors = scan('analysis A\r\n  show "open\r\nend\r\n')
    assert str(errors[0]) == 'Line 2: text has no closing quote: "open'
    assert [(t.lexeme, t.line) for t in tokens][-2:] == [("end", 3), ("$", 4)]


def test_eof_is_last_and_not_counted():
    tokens, _, _ = scan("show 1")
    assert tokens[-1].type is T.EOF
    assert len(visible_tokens(tokens)) == 2
    assert scan("")[0] == [Token(T.EOF, "$", 1)]


def test_token_string_format():
    assert str(Token(T.LOAD, "load", 3)) == "<KEYWORD, 3, load>"
    assert str(Token(T.ID, "students", 3)) == "<IDENTIFIER, 3, students>"
    assert str(Token(T.STRLIT, '"students.csv"', 3)) == '<TEXT, 3, "students.csv">'


def test_format_report():
    report = format_report(*scan("show x $"))
    assert report.startswith("Total tokens: 2")
    assert "<KEYWORD, 1, show>" in report
    assert "Line 1: unknown symbol '$'" in report


# --- First window ---

def test_window_run_shows_tokens_and_no_problems():
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file(str(ROOT / "app.py")).run()
    at.button[0].click().run()
    assert not at.exception
    assert at.metric[0].value == "83"
    assert len(at.tabs[0].dataframe) == 2  # Tokens tab: tokens + symbol table
    assert "No lexical errors" in [s.value for s in at.tabs[2].success]  # Problems tab


def test_window_shows_lexical_errors():
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file(str(ROOT / "app.py")).run()
    at.text_area[0].input((PROGRAMS / "error_2_numbers_names.sift").read_text(encoding="utf-8"))
    at.button[0].click().run()
    assert not at.exception
    assert len(at.error) == 5
    assert at.error[0].value.startswith("Line 4: malformed number")
