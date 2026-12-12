"""Phase 3 tests: symbol table, scopes and the 8 type rules (passing and failing cases)."""

from pathlib import Path

import pytest

from sift.checker import check
from sift.lexer import scan
from sift.parser import parse

PROGRAMS = Path(__file__).parent / "programs"

LOAD = 'load t from "t.csv" with (name text, score number)'   # used on line 2 below


def checked(body: str):
    """Check `analysis T` + body + `end`. Line 1 is `analysis T`, so body line k is line k + 1."""
    tokens, _, lex_errors = scan("analysis T\n" + body.strip("\n") + "\nend\n")
    assert lex_errors == []
    tree, _, syntax_error = parse(tokens)
    assert syntax_error is None
    return check(tree)


def messages(body: str) -> list[str]:
    return checked(body).messages


def ok(body: str) -> None:
    assert messages(body) == []


# --- Symbol table ---------------------------------------------------------------------

def test_symbol_table_of_the_sample_program():
    result = check(parse(scan((PROGRAMS / "correct_1_sample.sift").read_text(encoding="utf-8"))[0])[0])
    assert result.ok
    assert result.table.rows() == [
        {"Name": "students", "Kind": "table", "Type": "table", "Scope": "global", "Line": 3},
        {"Name": "name", "Kind": "column", "Type": "text", "Scope": "students", "Line": 3},
        {"Name": "score", "Kind": "column", "Type": "number", "Scope": "students", "Line": 3},
        {"Name": "hours", "Kind": "column", "Type": "number", "Scope": "students", "Line": 3},
        {"Name": "total", "Kind": "variable", "Type": "number", "Scope": "global", "Line": 4},
        {"Name": "passed", "Kind": "variable", "Type": "number", "Scope": "global", "Line": 6},
        {"Name": "avg", "Kind": "variable", "Type": "number", "Scope": "global", "Line": 7},
    ]


def test_block_scopes_are_labelled_and_nested():
    result = checked("""
let x = 1
if x > 0 then
  let y = 2
  if y > 1 then
    let z = 3
  done
otherwise
  let y = "two"
done
""")
    assert result.ok
    scopes = {(r["Name"], r["Line"]): r["Scope"] for r in result.table.rows()}
    assert scopes[("x", 2)] == "global"
    assert scopes[("y", 4)] == "block 1 (if, line 3)"
    assert scopes[("z", 6)] == "block 2 (if, line 5)"
    assert scopes[("y", 9)] == "block 1 (otherwise, line 8)"


# --- Scope checks ---------------------------------------------------------------------

def test_name_made_before_use():
    ok("let x = 1\nshow x")
    assert messages("show x") == ["Line 2: x was never made. Make it first with let."]
    assert messages("show x\nlet x = 1") == ["Line 2: x is used before it is made on line 3."]


def test_same_name_twice_in_one_scope():
    assert messages("let x = 1\nlet x = 2") == ["Line 3: x is already made on line 2."]
    assert messages(f"{LOAD}\nlet t = 1") == ["Line 3: t is already made on line 2."]
    assert messages('load t from "t.csv" with (a text, a number)') == [
        "Line 2: a is listed twice in the with list of t."]


def test_same_name_in_different_scopes_is_allowed():
    ok("let x = 1\nif x > 0 then\n  let x = 2\ndone")                 # a block may hide a global
    ok("if 1 > 0 then\n  let y = 1\notherwise\n  let y = 2\ndone")     # two sibling blocks
    ok(f'{LOAD}\nlet score = 5\nkeep t where score > 1')               # a variable named like a column


def test_block_variable_is_gone_after_done():
    ok("if 1 > 0 then\n  let y = 1\n  show y\ndone")
    assert messages("if 1 > 0 then\n  let y = 1\ndone\nshow y") == [
        "Line 5: y was made inside a block on line 3 and is gone after its done."]


def test_table_used_before_it_is_loaded():
    ok(f"{LOAD}\nshow count(t)")
    assert messages("show count(t)") == ["Line 2: t was never loaded. Load it first with load."]
    assert messages(f"show count(t)\n{LOAD}") == ["Line 2: t is used before it is loaded on line 3."]
    assert messages("keep t where 1 > 0") == ["Line 2: t was never loaded. Load it first with load."]


def test_keep_looks_in_columns_first_then_variables():
    result = checked(f"{LOAD}\nlet limit = 50\nlet score = 0\nkeep t where score > limit")
    assert result.ok
    keep = result.program.body[-1]
    assert keep.cond.left.symbol.kind == "column"         # score: the column, not the variable
    assert keep.cond.right.symbol.kind == "variable"      # limit: not a column, so a variable
    assert messages(f"{LOAD}\nkeep t where price > 100") == ["Line 3: price is not a column of t."]


def test_sort_and_plot_look_in_columns_only():
    ok(f"{LOAD}\nsort t by score desc\nplot bar t score by name")
    assert messages(f"{LOAD}\nlet x = 1\nsort t by x asc") == ["Line 4: t has no column called x."]
    assert messages(f"{LOAD}\nplot line t hours by name") == ["Line 3: t has no column called hours."]
    assert messages(f"{LOAD}\nplot line t score by day") == ["Line 3: t has no column called day."]


def test_a_variable_is_not_a_table():
    assert messages("let x = 1\nsort x by a asc") == ["Line 3: sort needs a table, but x is a number."]
    assert messages(f"{LOAD}\nt = 5") == ["Line 3: t is a table. Change a table with keep or sort."]
    assert messages(f"{LOAD}\nlet copy = t") == ["Line 3: copy cannot hold a table. let works with numbers and text."]


def test_load_inside_a_block_is_refused():
    assert messages(f"if 1 > 0 then\n  {LOAD}\ndone") == [
        "Line 3: load must be outside if blocks, so t is always loaded."]


def test_all_errors_are_collected_in_one_pass():
    assert messages("show a\nshow b\nshow c") == [
        "Line 2: a was never made. Make it first with let.",
        "Line 3: b was never made. Make it first with let.",
        "Line 4: c was never made. Make it first with let.",
    ]


def test_one_mistake_gives_one_message():
    # avg has no type after its error, so using it again does not report again
    assert messages("let avg = mean(t.score)\nshow avg + 1\nshow avg - 1") == [
        "Line 2: t was never loaded. Load it first with load."]


def test_the_brief_sample_with_errors():
    source = Path(__file__).resolve().parents[2] / "examples" / "sample_errors.sift"
    result = check(parse(scan(source.read_text(encoding="utf-8"))[0])[0])
    assert result.messages == [
        "Line 3: mean needs a number column, but city is text.",
        "Line 4: price is not a column of sales.",
        "Line 5: totl was never made. Make it first with let.",
        "Line 6: sales has no column called date.",
    ]


# --- Type rules -----------------------------------------------------------------------

def types_of(body: str) -> dict[str, str]:
    result = checked(body)
    assert result.ok, result.messages
    return {r["Name"]: r["Type"] for r in result.table.rows() if r["Kind"] == "variable"}


def test_rule_1_literals():
    assert types_of('let n = 60\nlet d = 78.4\nlet s = "hi"') == {"n": "number", "d": "number", "s": "text"}


def test_rule_2_let_and_assign():
    assert types_of('let x = 1\nx = 2\nlet s = "a"\ns = "b"') == {"x": "number", "s": "text"}
    assert messages('let x = 1\nx = "one"') == ["Line 3: x holds a number, so it cannot be given text."]
    assert messages('let s = "a"\ns = 2') == ["Line 3: s holds text, so it cannot be given a number."]
    assert messages("x = 1") == ["Line 2: x was never made. Make it first with let."]


def test_rule_3_arithmetic_on_numbers():
    assert types_of("let x = (1 + 2) * 3 / 4 - 5") == {"x": "number"}
    assert messages(f"{LOAD}\nshow t * 2") == ["Line 3: * needs numbers on both sides, but t is a table."]
    assert messages(f"{LOAD}\nshow t + 2") == [
        "Line 3: + needs numbers or text on both sides, but t is a table."]


def test_rule_4_text_join_and_text_errors():
    assert types_of('let a = "x" + 1\nlet b = 1 + "x"\nlet c = "x" + "y"') == {"a": "text", "b": "text", "c": "text"}
    assert messages('show "Total: " - 5') == ['Line 2: - needs numbers on both sides, but "Total: " is text.']
    assert messages('let s = "a"\nshow 2 * s') == ["Line 3: * needs numbers on both sides, but s is text."]
    assert messages('show ("a" + 1) / 2') == ["Line 2: / needs numbers on both sides, but the left side is text."]


@pytest.mark.parametrize("func", ["mean", "sum", "min", "max"])
def test_rule_5_aggregates_need_a_number_column(func):
    assert types_of(f"{LOAD}\nlet x = {func}(t.score)") == {"x": "number"}
    assert messages(f"{LOAD}\nlet x = {func}(t.name)") == [
        f"Line 3: {func} needs a number column, but name is text."]
    assert messages(f"{LOAD}\nlet x = {func}(t.age)") == ["Line 3: t has no column called age."]
    assert messages(f"{LOAD}\nlet x = {func}(t)") == [
        f"Line 3: {func} needs a column, written like {func}(t.column)."]


def test_rule_5_unknown_function():
    assert messages(f"{LOAD}\nshow avg(t.score)") == [
        "Line 3: avg is not a function. Use mean, sum, min, max or count."]


def test_rule_6_count_takes_a_table():
    assert types_of(f"{LOAD}\nlet n = count(t)") == {"n": "number"}
    assert messages(f"{LOAD}\nlet n = count(t.score)") == [
        "Line 3: count takes a table, like count(t), not a column."]
    assert messages("let x = 1\nshow count(x)") == ["Line 3: count needs a table, but x is a number."]


def test_rule_7_comparisons():
    ok('if 1 < 2 then\ndone\nif "a" == "b" then\ndone\nif "a" != "b" then\ndone')
    ok(f'{LOAD}\nkeep t where name == "Amal"\nkeep t where score >= 60')
    assert messages(f"{LOAD}\nkeep t where name > 3") == [
        "Line 3: name is text and 3 is a number, so they cannot be compared."]
    assert messages('if "a" < "b" then\ndone') == ["Line 2: text can only be compared with == or !=, not <."]
    assert messages(f"{LOAD}\nif t == 1 then\ndone") == ["Line 3: t is a table, so it cannot be compared."]


def test_rule_8_plot_needs_a_number_y():
    ok(f"{LOAD}\nplot bar t score by name\nplot line t score by score")
    assert messages(f"{LOAD}\nplot bar t name by score") == [
        "Line 3: plot needs a number column for y, but name is text."]


# --- The two error programs -----------------------------------------------------------

def program_messages(name: str) -> list[str]:
    tokens, _, _ = scan((PROGRAMS / name).read_text(encoding="utf-8"))
    return check(parse(tokens)[0]).messages


def test_error_program_1_scope():
    assert program_messages("error_1_scope.sift") == [
        "Line 3: total is used before it is made on line 5.",
        "Line 6: total is already made on line 5.",
        "Line 7: orders is used before it is loaded on line 16.",
        "Line 12: bonus was made inside a block on line 9 and is gone after its done.",
        "Line 13: profit was never made. Make it first with let.",
        "Line 14: colour is not a column of shop.",
        "Line 15: shop has no column called name.",
    ]


def test_error_program_2_types():
    assert program_messages("error_2_types.sift") == [
        "Line 4: mean needs a number column, but title is text.",
        'Line 5: - needs numbers on both sides, but "Total: " is text.',
        "Line 6: city is text and 3 is a number, so they cannot be compared.",
        "Line 7: plot needs a number column for y, but city is text.",
        "Line 9: n holds a number, so it cannot be given text.",
        "Line 10: count takes a table, like count(items), not a column.",
        "Line 11: text can only be compared with == or !=, not <.",
    ]
