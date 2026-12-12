"""Phase 3 tests: running the programs end to end, and the window.

The expected values are computed here, independently, with pandas on the
CSV files; they are not taken from the generator's output.
"""

from pathlib import Path

import pandas as pd
import pytest

from sift.pipeline import compile_and_run

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
PROGRAMS = Path(__file__).parent / "programs"


def run_program(name: str, **kwargs):
    outcome = compile_and_run((PROGRAMS / name).read_text(encoding="utf-8"), **kwargs)
    assert outcome.failed is None, (outcome.failed, outcome.check and outcome.check.messages,
                                    outcome.run and outcome.run.error)
    return outcome.run


def kinds(run) -> list[str]:
    return [o.kind for o in run.outputs]


# --- The three correct programs ---------------------------------------------------------

def test_correct_1_sample_program():
    df = pd.read_csv(DATA / "students.csv")
    passing = df[df["score"] >= 60].sort_values("score", ascending=False)
    avg = passing["score"].mean()

    run = run_program("correct_1_sample.sift")
    assert kinds(run) == ["text", "text", "text", "table", "chart"]
    assert run.texts == [
        f"Passed: {len(passing)} of {len(df)}",
        f"Average score of passing students: {avg}",
        "Great class!" if avg > 80 else "Room to improve.",
    ]
    # The brief's expected output, in words.
    assert run.texts == ["Passed: 5 of 8", "Average score of passing students: 78.4", "Room to improve."]
    table = run.outputs[3]
    assert table.rows == len(passing) == 5
    assert list(table.value["name"]) == list(passing["name"]) == ["Huda", "Amal", "Lina", "Dana", "Khalid"]
    assert run.outputs[4].info == {"kind": "bar", "y": "score", "x": "name", "points": 5}


def test_correct_2_weather():
    df = pd.read_csv(DATA / "weather.csv")
    riyadh = df[df["city"] == "Riyadh"]
    avg, hot, cool, rain = riyadh["temp_c"].mean(), riyadh["temp_c"].max(), riyadh["temp_c"].min(), riyadh["rain_mm"].sum()
    assert avg > 25 and rain > 0                       # the branch the program should take

    run = run_program("correct_2_weather.sift")
    assert kinds(run) == ["text", "text", "text", "text", "table", "chart"]
    assert run.texts == [
        f"Riyadh: {len(riyadh)} of {len(df)} days",
        f"Average temperature: {avg}",
        f"A warm week with {rain} mm of rain",
        f"Range: {cool} to {hot} ({hot - cool} degrees)",
    ]
    table = run.outputs[4]
    assert table.rows == len(riyadh) == 7
    assert list(table.value["day"]) == sorted(riyadh["day"])
    assert run.outputs[5].info == {"kind": "line", "y": "temp_c", "x": "day", "points": 7}


def test_correct_3_items():
    df = pd.read_csv(DATA / "items.csv")
    kept = df[(df["price"] >= 20) & (df["city"] != "Dammam")].sort_values("price", ascending=False)
    stock = kept["qty"].sum()
    assert stock >= 10                                  # so the empty block is the one skipped

    run = run_program("correct_3_items.sift")
    assert kinds(run) == ["text", "text", "table", "chart"]
    assert run.texts == [f"Items at 20 SAR or more: {len(kept)}", f"Units in stock: {stock}"]
    table = run.outputs[2]
    assert table.rows == len(kept) == 9
    assert list(table.value["title"]) == list(kept["title"])
    assert run.outputs[3].info == {"kind": "bar", "y": "qty", "x": "title", "points": 9}


def test_show_prints_only_the_first_10_rows():
    outcome = compile_and_run('analysis T\n load w from "weather.csv" with (day number, city text)\n show w\nend')
    table = outcome.run.outputs[0]
    assert table.rows == 14 and len(table.value) == 10


@pytest.mark.parametrize("name", ["error_1_scope.sift", "error_2_types.sift"])
def test_error_programs_stop_at_the_checker(name):
    outcome = compile_and_run((PROGRAMS / name).read_text(encoding="utf-8"))
    assert outcome.failed == "checker"
    assert outcome.python is None and outcome.run is None


# --- CSV files and run-time errors -------------------------------------------------------

SAMPLE = (PROGRAMS / "correct_1_sample.sift").read_text(encoding="utf-8")


def test_missing_column_gives_a_plain_message():
    outcome = compile_and_run(SAMPLE.replace("hours number", "hourz number"))
    assert outcome.failed == "run"
    assert outcome.run.error == "Line 3: students.csv has no column called hourz."


def test_missing_file_gives_a_plain_message(tmp_path):
    outcome = compile_and_run(SAMPLE, data_dir=tmp_path)
    assert outcome.run.error == "Line 3: students.csv was not found. Upload it, or put it in the data folder."


def test_an_uploaded_csv_with_the_same_name_is_used():
    upload = b"name,score,hours\nZed,99,1\nYara,20,2\n"
    run = compile_and_run(SAMPLE, uploads={"students.csv": upload}).run
    assert run.error is None
    assert run.texts[0] == "Passed: 1 of 2"
    # An upload with another name is ignored: data/students.csv is used.
    assert compile_and_run(SAMPLE, uploads={"other.csv": upload}).run.texts[0] == "Passed: 5 of 8"


def test_a_number_column_that_holds_text_is_reported():
    upload = b"name,score,hours\nZed,high,1\n"
    run = compile_and_run(SAMPLE, uploads={"students.csv": upload}).run
    assert run.error == "Line 3: students.csv: score should hold numbers, but it has 'high'."


def test_division_by_zero_is_reported_on_its_line():
    outcome = compile_and_run("analysis T\n let a = 1\n let b = a / 0\nend")
    assert outcome.run.error == "Line 3: division by zero."


def test_the_phase_1_and_2_correct_programs_run_too():
    for path in sorted(ROOT.glob("tests/phase[12]/programs/correct_*.sift")):
        outcome = compile_and_run(path.read_text(encoding="utf-8"))
        assert outcome.failed is None, (path.name, outcome.run and outcome.run.error)


# --- The window --------------------------------------------------------------------------

def window(source: str):
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60).run()
    at.text_area[0].input(source)
    at.button[0].click().run()
    assert not at.exception
    return at


def test_window_runs_the_sample():
    at = window(SAMPLE)
    tokens_tab, parse_tab, problems_tab, code_tab, symbols_tab = at.tabs
    assert at.code[0].value == "Passed: 5 of 8\nAverage score of passing students: 78.4\nRoom to improve."
    assert len(at.main.dataframe) >= 1                   # the result table (plus the tabs' tables)
    assert [s.value for s in problems_tab.success] == [
        "No lexical errors", "No syntax errors", "No type or scope errors", "The program ran without errors"]
    assert code_tab.code[0].value.startswith('students = pd.read_csv("students.csv"')
    assert len(symbols_tab.dataframe[0].value) == 7
    assert list(symbols_tab.dataframe[0].value.columns) == ["Name", "Kind", "Type", "Scope", "Line"]


def test_window_stops_at_the_checker():
    at = window((PROGRAMS / "error_2_types.sift").read_text(encoding="utf-8"))
    problems_tab, code_tab = at.tabs[2], at.tabs[3]
    assert problems_tab.warning[0].value.startswith("Stopped at the checker (scope and type errors)")
    assert len(problems_tab.error) == 7
    assert problems_tab.error[0].value == "Line 4: mean needs a number column, but title is text."
    assert "No Python code" in code_tab.info[0].value


def test_window_shows_a_run_error():
    at = window(SAMPLE.replace("hours number", "hourz number"))
    problems_tab = at.tabs[2]
    assert problems_tab.warning[0].value.startswith("Stopped at the run")
    assert [e.value for e in problems_tab.error] == ["Line 3: students.csv has no column called hourz."]
