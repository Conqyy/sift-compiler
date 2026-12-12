"""Smoke tests for the project scaffold."""

import importlib
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]

MODULES = [
    "sift",
    "sift.tokens",
    "sift.lexer",
    "sift.grammar",
    "sift.slr_table", "sift.slr_table_data", "sift.first_follow", "sift.lr0_expr",
    "sift.parser",
    "sift.checker",
    "sift.codegen",
    "sift.runtime",
]


@pytest.mark.parametrize("name", MODULES)
def test_module_imports(name):
    importlib.import_module(name)


def test_students_csv_has_8_rows():
    df = pd.read_csv(ROOT / "data" / "students.csv")
    assert list(df.columns) == ["name", "score", "hours"]
    assert len(df) == 8


def test_keywords_and_grammar_shape():
    from sift.grammar import NONTERMINALS, PRODUCTIONS, TERMINALS
    from sift.tokens import KEYWORDS

    assert len(KEYWORDS) == 22
    assert len(PRODUCTIONS) == 35
    used = {sym for _, rhs in PRODUCTIONS for sym in rhs}
    assert used <= NONTERMINALS | TERMINALS


def test_app_launches():
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file(str(ROOT / "app.py")).run()
    assert not at.exception
    assert [t.label for t in at.tabs] == ["Tokens", "Parse", "Problems", "Python code", "Symbols"]
