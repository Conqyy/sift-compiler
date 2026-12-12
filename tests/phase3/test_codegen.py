"""Phase 3 tests: the Python the code generator writes."""

from pathlib import Path

from sift.checker import check
from sift.codegen import generate, generate_lines
from sift.lexer import scan
from sift.parser import parse

PROGRAMS = Path(__file__).parent / "programs"

# Copied character for character from the brief, section 5.3.
BRIEF_SAMPLE_PYTHON = """\
students = pd.read_csv("students.csv", usecols=["name", "score", "hours"])
total = len(students)
students = students[students["score"] >= 60]
passed = len(students)
avg = students["score"].mean()
show(str(str(str("Passed: ") + str(passed)) + str(" of ")) + str(total))
show(str("Average score of passing students: ") + str(avg))
if avg > 80:
    show("Great class!")
else:
    show("Room to improve.")
students = students.sort_values("score", ascending=False)
show(students)
plot("bar", students, "score", "name")"""


def python_of(source: str) -> str:
    result = check(parse(scan(source)[0])[0])
    assert result.ok, result.messages
    return generate(result.program)


def python_body(body: str) -> str:
    return python_of("analysis T\n" + body.strip("\n") + "\nend\n")


LOAD = 'load t from "t.csv" with (name text, score number)'
LOAD_PY = 't = pd.read_csv("t.csv", usecols=["name", "score"])'


def test_sample_program_gives_exactly_the_brief_python():
    assert python_of((PROGRAMS / "correct_1_sample.sift").read_text(encoding="utf-8")) == BRIEF_SAMPLE_PYTHON


def test_each_statement_form():
    assert python_body(LOAD) == LOAD_PY
    assert python_body("let x = 1\nx = x + 2") == "x = 1\nx = x + 2"
    assert python_body(f"{LOAD}\nkeep t where score < 50").endswith('t = t[t["score"] < 50]')
    assert python_body(f"{LOAD}\nsort t by name asc").endswith('t = t.sort_values("name", ascending=True)')
    assert python_body(f"{LOAD}\nsort t by name desc").endswith('t = t.sort_values("name", ascending=False)')
    assert python_body('show "hi"') == 'show("hi")'
    assert python_body(f"{LOAD}\nplot line t score by name").endswith('plot("line", t, "score", "name")')


def test_functions():
    body = f"{LOAD}\nlet a = mean(t.score)\nlet b = sum(t.score)\nlet c = min(t.score)\nlet d = max(t.score)\nlet n = count(t)"
    assert python_body(body).splitlines()[1:] == [
        'a = t["score"].mean()', 'b = t["score"].sum()', 'c = t["score"].min()',
        'd = t["score"].max()', "n = len(t)"]


def test_brackets_and_precedence_are_kept():
    assert python_body("let x = (1 + 2) * 3 - 4 / 2") == "x = (1 + 2) * 3 - 4 / 2"
    assert python_body("let x = 1 - (2 - 3)") == "x = 1 - (2 - 3)"


def test_text_joins_nest_str_calls():
    assert python_body('show "a" + 1') == 'show(str("a") + str(1))'
    assert python_body('show "a" + 1 + "b"') == 'show(str(str("a") + str(1)) + str("b"))'
    assert python_body("show 1 + 2") == "show(1 + 2)"                 # numbers: no str()


def test_if_otherwise_nested_with_four_spaces_and_pass():
    code = python_body("""
let x = 1
if x > 0 then
  if x < 5 then
    show "small"
  otherwise
  done
otherwise
  show "none"
done
if x == 1 then
done
""")
    assert code == "\n".join([
        "x = 1",
        "if x > 0:",
        "    if x < 5:",
        '        show("small")',
        "    else:",
        "        pass",
        "else:",
        '    show("none")',
        "if x == 1:",
        "    pass",
    ])


def test_keep_without_a_column_keeps_all_rows_or_none():
    assert python_body(f"{LOAD}\nlet go = 1\nkeep t where go == 1").endswith("t = t if go == 1 else t.head(0)")


def test_text_join_on_a_column_inside_keep():
    assert python_body(f'{LOAD}\nkeep t where name + "!" == "Amal!"').endswith(
        't = t[t["name"].astype(str) + str("!") == "Amal!"]')


def test_python_names_that_would_clash_are_renamed():
    # A block variable that hides a global one gets its own Python name.
    assert python_body("let x = 1\nif x > 0 then\n  let x = 2\n  show x\ndone\nshow x") == "\n".join(
        ["x = 1", "if x > 0:", "    x_2 = 2", "    show(x_2)", "show(x)"])
    # Python keywords and the helper names are renamed too.
    assert python_body("let class = 1\nlet len = 2\nshow class + len") == "class_ = 1\nlen_ = 2\nshow(class_ + len_)"


def test_numbers_and_text_literals():
    assert python_body("show 007 + 0.50") == "show(7 + 0.50)"           # 007 is not valid Python
    assert python_body('show "C:\\data"') == 'show("C:\\\\data")'       # a backslash stays a backslash


def test_line_map_points_back_to_sift_lines():
    lines = generate_lines(check(parse(scan((PROGRAMS / "correct_1_sample.sift").read_text(encoding="utf-8"))[0])[0]).program)
    assert [sift for _, sift in lines] == [3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 15, 16, 17]
