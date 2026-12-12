# Phase 3 report facts (verified)

Everything below comes from running the code on branch `phase3-khalid`. Numbers, messages, outputs and code are copied from real output, not written by hand. To see them again:

```text
python -m sift.checker <file.sift>   # symbol table, then the checker's errors (or "No type or scope errors")
python -m sift.codegen <file.sift>   # the generated Python
streamlit run app.py                 # the window
pytest                               # all tests
```

## 1. Pipeline

```
source ─► scanner ─► parser ─► AST ─► checker ─► code generator ─► exec
          (tokens)   (tree)          (symbols,   (Python)          (printed values,
                                      errors)                       tables, charts)
```

- `sift/pipeline.py`, `compile_and_run(source, uploads)`, runs the phases in order and **stops at the first phase that finds errors**. `Outcome.failed` is `"scanner"`, `"parser"`, `"checker"`, `"run"` or `None`.
- The Problems tab names that phase in a yellow box, e.g. `Stopped at the checker (scope and type errors). The phases after it did not run.`
- The scanner and parser are unchanged from Phases 1 and 2. Phase 3 reads their output only.

New files: `sift/ast.py`, `sift/symbols.py`, `sift/checker.py` (was a stub), `sift/codegen.py` (was a stub), `sift/runtime.py` (was a stub), `sift/pipeline.py`. Changed: `app.py`.

## 2. The symbol table (`sift/symbols.py`)

### Entry fields

Each entry (`Symbol`) stores the five fields the brief asks for:

| Field | Values | Example |
|---|---|---|
| name | lowercase, as the scanner stores it | `score` |
| kind | `table`, `column`, `variable` | `column` |
| type | `number`, `text`, `table` (`unknown` when its value had an error) | `number` |
| scope | `global`; `block N (if, line L)` or `block N (otherwise, line L)`, where N is the block depth; or the table's name for a column | `students` |
| line | the declaration line | `3` |

It also keeps two things for internal use: `written` (the name as typed, for messages) and `py_name` (the name used in the generated Python, see §5).

### The three scopes

| Scope | What goes in it | Where it lives in the code |
|---|---|---|
| Global | tables made by `load`; variables made by `let` at the top level | the bottom `Scope` of `SymbolTable.stack` |
| Block | a `let` inside an `if` or `otherwise` body. It is visible only until that body's `done`. Blocks nest. | `SymbolTable.open_block` pushes a new `Scope` and `close_block` pops it. Popped entries move to `SymbolTable.closed`, so the checker can explain "gone after its done". |
| Column | one small scope per table, holding its columns and their types, filled from `with (...)` | `SymbolTable.columns[table]`, made by `declare` for a table and filled by `declare_column` |

The if body and the otherwise body are **two separate blocks**. So `let note` can appear in each (test 2).

### How lookup works

- **A table or variable:** `SymbolTable.lookup(name)` searches the scope stack from the top (the innermost open block) down to global, and the first match wins. A block may therefore hide a global variable of the same name.
- **In `keep t where …`:** `Checker.name` first calls `lookup_column(t, name)` (t's columns). Only if that fails does it call `lookup(name)` (the variables).
- **In `sort t by c`, `plot … t y by x` and `mean(t.c)`/`sum`/`min`/`max`:** `Checker.column` calls `lookup_column` only, so a variable is never found there.
- `SymbolTable.entries` keeps every entry ever made, in declaration order, so the Symbols tab can show the whole table after the run.

### Scope checks

| Check | Where | Message (example) |
|---|---|---|
| A name must be made before it is used | `Checker.missing` (called from `name`, `stmt_assign`) | `Line 5: totl was never made. Make it first with let.` |
| … when it is made later in the program | `Checker.missing` | `Line 3: total is used before it is made on line 5.` |
| … when it was made in a block that has ended | `Checker.missing` | `Line 12: bonus was made inside a block on line 9 and is gone after its done.` |
| … in a `keep` condition (neither a column nor a variable) | `Checker.missing` | `Line 4: price is not a column of sales.` |
| The same name cannot be made twice in the same scope | `Checker.duplicate` (`stmt_let`, `stmt_load`) | `Line 6: total is already made on line 5.` |
| … a column twice in one `with` list | `Checker.stmt_load` | `Line 2: a is listed twice in the with list of t.` |
| A table cannot be used before it is loaded | `Checker.table_ref` | `Line 7: orders is used before it is loaded on line 16.` / `Line 12: stock was never loaded. Load it first with load.` |
| A column must belong to the table (sort, plot, t.c) | `Checker.column` | `Line 6: sales has no column called date.` |
| keep/sort/plot/count need a table | `Checker.table_ref` | `Line 3: sort needs a table, but x is a number.` |
| load only outside if blocks (our decision, §13) | `Checker.stmt_load` | `Line 3: load must be outside if blocks, so t is always loaded.` |

The brief's sample with errors (`examples/sample_errors.sift`) gives exactly the brief's four messages:

```text
Line 3: mean needs a number column, but city is text.
Line 4: price is not a column of sales.
Line 5: totl was never made. Make it first with let.
Line 6: sales has no column called date.
```

### Symbols tab for the sample program

| Name | Kind | Type | Scope | Line |
|---|---|---|---|---|
| students | table | table | global | 3 |
| name | column | text | students | 3 |
| score | column | number | students | 3 |
| hours | column | number | students | 3 |
| total | variable | number | global | 4 |
| passed | variable | number | global | 6 |
| avg | variable | number | global | 7 |

Screenshot: `p3_test1_symbols.jpg`. Test 2's Symbols tab (`p3_test2_symbols.jpg`) shows the block scopes. It has two `note` entries, `block 1 (if, line 13)` on line 14 and `block 1 (otherwise, line 20)` on line 21.

## 3. How the checker works (`sift/checker.py`)

- `check(tree)` builds the AST (`sift/ast.py`) from the parse tree. It then walks the statements **once, in program order** (`Checker.block` → `stmt_load`, `stmt_let`, `stmt_assign`, `stmt_keep`, `stmt_sort`, `stmt_show`, `stmt_plot`, `stmt_if`).
- `Checker.expr` works out each expression's type and stores it on the node (`Expr.type`).
- **Every error is collected in one pass.** Nothing stops at the first error. The list is sorted by line at the end; the sort is stable, so errors on the same line keep their order.
- **One mistake gives one message.** An expression with an error gets type `None`, and every check skips a `None` operand. Example: `let avg = mean(t.score)` with t never loaded, then `show avg + 1` and `show avg - 1`, gives only `Line 2: t was never loaded. Load it first with load.`
- Every error is a `CheckError(line, message, rule)` and prints as `Line N: message`. The `rule` tag is `scope`, `Rule 1`–`Rule 8` or `other`, which makes it easy to show where each rule fires.
- The checker leaves its results on the AST: `Name.symbol`, `Name.column_of` (set when a name in keep is a column), `Stmt.symbol` and `Aggregate.table_symbol`/`Count.table_symbol`. The code generator reads them.
- Each rule is marked in the code with a comment `# Rule 1` … `# Rule 8`, and each scope check with `# Scope`.

## 4. The 8 type rules

All 8 rules from brief §5.2 are implemented.

| # | Rule | Checked in | Passing example → type | Failing example → exact message |
|---|---|---|---|---|
| 1 | `60` is a number, `"hi"` is text | `Checker._expr` (Num and Text branches) | `let n = 60` → number; `let s = "hi"` → text | (a literal always has a type, so this rule cannot fail) |
| 2 | `let x = e` gives x the type of e; a later `x = e2` needs the same type | `Checker.stmt_let`, `Checker.stmt_assign` | `let x = 1` then `x = 2` | `x = "one"` after `let x = 1` → `Line 3: x holds a number, so it cannot be given text.`<br>`let copy = t` (a table) → `Line 3: copy cannot hold a table. let works with numbers and text.`<br>`t = 5` (t a table) → `Line 3: t is a table. Change a table with keep or sort.` |
| 3 | `+ - * /` on two numbers gives a number | `Checker.binop` | `let x = (1 + 2) * 3 / 4 - 5` → number | `show t * 2` → `Line 3: * needs numbers on both sides, but t is a table.`<br>`show t + 2` → `Line 3: + needs numbers or text on both sides, but t is a table.` |
| 4 | `+` with text on either side gives text; `- * /` on text is an error | `Checker.binop` | `"x" + 1`, `1 + "x"`, `"x" + "y"` → text | `show "Total: " - 5` → `Line 5: - needs numbers on both sides, but "Total: " is text.`<br>`show ("a" + 1) / 2` → `Line 2: / needs numbers on both sides, but the left side is text.` |
| 5 | `mean`, `sum`, `min`, `max` take `t.c`, c a number column; result number | `Checker.aggregate` (and `Checker.count` for `mean(t)`) | `let x = mean(t.score)` → number | `mean(items.title)` → `Line 4: mean needs a number column, but title is text.`<br>`mean(t)` → `Line 3: mean needs a column, written like mean(t.column).`<br>`avg(t.score)` → `Line 3: avg is not a function. Use mean, sum, min, max or count.` |
| 6 | `count` takes a table; result number | `Checker.count` (and `Checker.aggregate` for `count(t.c)`) | `let n = count(t)` → number | `count(items.qty)` → `Line 10: count takes a table, like count(items), not a column.`<br>`count(x)`, x a number → `Line 3: count needs a table, but x is a number.` |
| 7 | A comparison is valid with two numbers, or two texts with `==`/`!=` (in keep and if) | `Checker.cond` | `score >= 60`, `name == "Amal"`, `"a" != "b"` | `keep items where city > 3` → `Line 6: city is text and 3 is a number, so they cannot be compared.`<br>`if "a" < "b"` → `Line 11: text can only be compared with == or !=, not <.`<br>`if t == 1` → `Line 3: t is a table, so it cannot be compared.` |
| 8 | plot needs a number column for y; any column for x | `Checker.stmt_plot` | `plot bar t score by name`, `plot line t score by score` | `plot bar items city by title` → `Line 7: plot needs a number column for y, but city is text.` |

In the messages, operands are named as typed when they are short: a name, a literal, `mean(t.c)` or `count(t)`. Otherwise the message says "the left side" or "the right side".

## 5. Code generation (`sift/codegen.py`)

`generate(program)` returns the code. `generate_lines(program)` also returns, for each Python line, the Sift line it came from. The run uses this to report errors on the right Sift line.

| Sift | Python |
|---|---|
| `load t from "f.csv" with (a text, b number)` | `t = pd.read_csv("f.csv", usecols=["a", "b"])` |
| `let x = e` / `x = e` | `x = e` |
| `keep t where c >= 60` (condition uses a column) | `t = t[t["c"] >= 60]` |
| `keep t where go == 1` (no column in the condition) | `t = t if go == 1 else t.head(0)` |
| `sort t by c asc` / `desc` | `t = t.sort_values("c", ascending=True)` / `ascending=False` |
| `show e` | `show(e)` |
| `plot bar t y by x` / `plot line …` | `plot("bar", t, "y", "x")` / `plot("line", …)` |
| `if c then A otherwise B done` | `if c:` / 4-space indented A / `else:` / indented B (nested ifs nest the indentation) |
| `if c then done` (empty body) | `if c:` / `    pass` |
| `count(t)` | `len(t)` |
| `mean(t.c)`, `sum`, `min`, `max` | `t["c"].mean()`, `.sum()`, `.min()`, `.max()` |
| `a + b`, either side text | `str(a) + str(b)` (a nested join nests: `str(str(a) + str(b)) + str(c)`) |
| `a + b`, `a - b`, `a * b`, `a / b` on numbers | same, brackets kept as written: `(1 + 2) * 3` |
| a text join on a column inside keep | `t["name"].astype(str) + str("!")` |
| `"text"` | `"text"` (a backslash is doubled so it stays a backslash) |
| `007` | `7` (Python does not accept leading zeros) |

**Python names.** A table or variable keeps its Sift name in Python, with two exceptions (`SymbolTable.python_name`):

- A Python keyword or a helper name (`pd`, `show`, `plot`, `len`, `str`) gets `_` added, so `class` becomes `class_`.
- A block `let` that hides a visible variable gets a new name (`x` → `x_2`), because Python has no block scope.

None of the 5 test programs needs either change.

### Full generated Python: sample program (test 1)

Compared character for character with brief §5.3 by `test_sample_program_gives_exactly_the_brief_python`. They match exactly.

```python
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
plot("bar", students, "score", "name")
```

### Full generated Python: test 2 (`correct_2_weather.sift`), 23 lines

```python
weather = pd.read_csv("weather.csv", usecols=["day", "city", "temp_c", "rain_mm"])
days = len(weather)
weather = weather[weather["city"] == "Riyadh"]
avg = weather["temp_c"].mean()
hottest = weather["temp_c"].max()
coolest = weather["temp_c"].min()
rain = weather["rain_mm"].sum()
spread = hottest - coolest
show(str(str(str(str("Riyadh: ") + str(len(weather))) + str(" of ")) + str(days)) + str(" days"))
show(str("Average temperature: ") + str(avg))
if avg > 25:
    note = "warm"
    if rain > 0:
        show(str(str(str(str("A ") + str(note)) + str(" week with ")) + str(rain)) + str(" mm of rain"))
    else:
        show(str(str("A ") + str(note)) + str(" and dry week"))
else:
    note = "cool"
    show(str(str("A ") + str(note)) + str(" week"))
show(str(str(str(str(str(str("Range: ") + str(coolest)) + str(" to ")) + str(hottest)) + str(" (")) + str(spread)) + str(" degrees)"))
weather = weather.sort_values("day", ascending=True)
show(weather)
plot("line", weather, "temp_c", "day")
```

## 6. Running the code (`sift/runtime.py`)

- `execute(code, …)` runs the code with `exec(compile(code, "<sift>", "exec"), namespace)`. The namespace holds exactly `pd`, `show` and `plot`.
- `show(value)` records text (`str(value)`), or, for a table, its first 10 rows and its total row count. Example: `show w` on the 14-row weather table gives 10 rows and the caption "Table: 14 rows, first 10 shown".
- `plot(kind, table, y, x)` draws a matplotlib `Figure`, 7 × 3.6 inches at 100 dpi. A bar chart is `ax.bar`, a line chart is `ax.plot` with round markers. The axes are labelled y and x, and the title is `"<y> by <x>"`.
- `pd` is pandas, except that `pd.read_csv` first finds the file:
  1. a CSV uploaded in the window whose file name is the same as the name in `load` (an exact match, then one that ignores upper and lower case);
  2. otherwise `data/<name>`.
- Plain run-time messages (each with the Sift line where it happened):

| Problem | Message |
|---|---|
| a declared column is missing | `Line 3: students.csv has no column called hourz.` (pandas' `ValueError` is caught; the header is read to find which column) |
| the file is missing | `Line 3: students.csv was not found. Upload it, or put it in the data folder.` |
| a `number` column holds text | `Line 3: students.csv: score should hold numbers, but it has 'high'.` |
| division by zero | `Line 3: division by zero.` |
| anything else | `Line N: the Python code failed: <type>: <message>` |

- A column declared `text` that pandas reads as numbers is turned into text, so the declared type is what the program sees.
- The window draws the collected outputs. Printed values go into one text block, tables use `st.dataframe` with a caption "Table: N rows" and charts use `st.pyplot`.

## 7. The window (`app.py`)

- A code box (`st.text_area`) and a CSV uploader (`st.file_uploader`, several files allowed) sit above a Run button.
- The **Result** area holds printed values, tables (`st.dataframe`) and charts (`st.pyplot`).
- Tabs: **Tokens**, **Parse** (trace and tree), **Problems**, **Python code** and **Symbols**. The first four are in the same places as before; Symbols is new.
- Problems shows one line per phase that ran:
  - `No lexical errors`, `No syntax errors`, `No type or scope errors` and `The program ran without errors` (green);
  - or the errors of the phase that failed (red), with the yellow `Stopped at …` line above them.
- When a phase fails, the Result area says `Nothing ran: the run stopped at the checker (scope and type errors). See the Problems tab.`
- The Python code tab shows the code with long lines wrapped. The Symbols tab shows the five fields and one line explaining the lookup order.

## 8. The 2 CSV files

| File | Columns (type) | Rows | Content |
|---|---|---|---|
| `data/weather.csv` | `day` (number), `city` (text), `temp_c` (number), `rain_mm` (number) | 14 | 7 days each for Riyadh and Jeddah. The Riyadh day-3 row is the last row of the file, so `sort` has something to do. |
| `data/items.csv` | `title` (text), `price` (number), `qty` (number), `city` (text) | 15 | items sold by a small shop in Riyadh, Jeddah and Dammam, prices in SAR |

`data/students.csv` is unchanged (8 rows: name, score, hours).

The column names are the ones the Phase 1 and Phase 2 test programs already declare (`items.csv`: title, price, qty, city; `weather.csv`: city, temp_c, rain_mm). So all six of those correct programs now also run to the end (`test_the_phase_1_and_2_correct_programs_run_too`).

## 9. The five Phase 3 test programs (`tests/phase3/programs/`)

Tokens are counted without the end marker; steps are parser trace rows.

### Test 1: `correct_1_sample.sift` (correct)

**Purpose:** the sample program from the brief. It is the same file as `examples/sample.sift`.

- **Tokens:** 83, no lexical errors.
- **Parser:** 175 steps, accept.
- **Checker:** no errors, 7 symbol-table entries (§2).
- **Printed output:**

  ```text
  Passed: 5 of 8
  Average score of passing students: 78.4
  Room to improve.
  ```
- **Table:** 5 rows × 3 columns (name, score, hours): Huda 91, Amal 85, Lina 77, Dana 73, Khalid 66.
- **Chart:** bar chart, score by name, 5 bars.
- **Python:** 14 lines, equal to the brief.
- **Screenshots:** `p3_test1_result.jpg` (700 × 731), `p3_test1_python.jpg` (700 × 349) and `p3_test1_symbols.jpg` (700 × 348). For this run `students.csv` was uploaded in the window.

### Test 2: `correct_2_weather.sift` (correct, uses `weather.csv`)

**Purpose:** a block-scoped `let` (`note` in the if body and again in the otherwise body), nested ifs, every aggregate (count, mean, max, min, sum), text joins, a text `==` comparison in keep, and a line plot.

```text
# Phase 3 test 2: block scope, nested ifs, every aggregate, a text join, a line plot
analysis Weather
  load weather from "weather.csv" with (day number, city text, temp_c number, rain_mm number)
  let days = count(weather)
  keep weather where city == "Riyadh"
  let avg = mean(weather.temp_c)
  let hottest = max(weather.temp_c)
  let coolest = min(weather.temp_c)
  let rain = sum(weather.rain_mm)
  let spread = hottest - coolest
  show "Riyadh: " + count(weather) + " of " + days + " days"
  show "Average temperature: " + avg
  if avg > 25 then
    let note = "warm"
    if rain > 0 then
      show "A " + note + " week with " + rain + " mm of rain"
    otherwise
      show "A " + note + " and dry week"
    done
  otherwise
    let note = "cool"
    show "A " + note + " week"
  done
  show "Range: " + coolest + " to " + hottest + " (" + spread + " degrees)"
  sort weather by day asc
  show weather
  plot line weather temp_c by day
end
```

- **Tokens:** 164, no lexical errors.
- **Parser:** 353 steps, accept.
- **Checker:** no errors, 13 symbol-table entries. Two of them are the `note` block entries.
- **Printed output:**

  ```text
  Riyadh: 7 of 14 days
  Average temperature: 30.0
  A warm week with 5.7 mm of rain
  Range: 27 to 33 (6 degrees)
  ```
- **Table:** 7 rows × 4 columns, days 1–7 in order. temp_c: 27, 29, 31, 30, 28, 32, 33. rain_mm: 0.0, 0.0, 4.5, 1.2, 0.0, 0.0, 0.0.
- **Chart:** line chart, temp_c by day, 7 points.
- **Python:** 23 lines (§5).
- **Screenshots:** `p3_test2_result.jpg` (700 × 808), `p3_test2_python.jpg` (700 × 571) and `p3_test2_symbols.jpg` (700 × 520).

### Test 3: `correct_3_items.sift` (correct, uses `items.csv`)

**Purpose:** keep with a column and a variable, a sort, a bar plot and an empty block.

- In `keep items where price >= limit`, `price` is found in the columns of items, because columns come first. This is so even though a variable `price` was made on line 4. `limit` is not a column, so it is found in the variables. The generated line is `items = items[items["price"] >= limit]`.
- The program also has a text `!=` in keep, `sum`, `count`, `sort … desc`, and an if with an empty if body (→ `pass`) and a non-empty otherwise.

```text
# Phase 3 test 3: keep with a column and a variable, a sort, a bar plot, an empty block
analysis Shop
  load items from "items.csv" with (title text, price number, qty number, city text)
  let price = 0
  let limit = 20
  keep items where price >= limit   # price: a column of items (columns first); limit: a variable
  keep items where city != "Dammam"
  let stock = sum(items.qty)
  show "Items at " + limit + " SAR or more: " + count(items)
  if stock < 10 then
  otherwise
    show "Units in stock: " + stock
  done
  sort items by price desc
  show items
  plot bar items qty by title
end
```

- **Tokens:** 85, no lexical errors.
- **Parser:** 179 steps, accept.
- **Checker:** no errors, 8 symbol-table entries (items, 4 columns, and the variables price, limit and stock).
- **Printed output:**

  ```text
  Items at 20 SAR or more: 9
  Units in stock: 95
  ```
- **Table:** 9 rows × 4 columns, price descending: Abaya 150, Oud perfume 120, Thobe 95, Coffee pot 75, Prayer mat 60, Dates box 45, Incense burner 40, Arabic coffee 35, Saffron jar 28.
- **Chart:** bar chart, qty by title, 9 bars.
- **Python:** 14 lines:

  ```python
  items = pd.read_csv("items.csv", usecols=["title", "price", "qty", "city"])
  price = 0
  limit = 20
  items = items[items["price"] >= limit]
  items = items[items["city"] != "Dammam"]
  stock = items["qty"].sum()
  show(str(str(str("Items at ") + str(limit)) + str(" SAR or more: ")) + str(len(items)))
  if stock < 10:
      pass
  else:
      show(str("Units in stock: ") + str(stock))
  items = items.sort_values("price", ascending=False)
  show(items)
  plot("bar", items, "qty", "title")
  ```
- **Screenshots:** `p3_test3_result.jpg` (700 × 828) and `p3_test3_python.jpg` (700 × 348).

### Test 4: `error_1_scope.sift` (scope errors)

**Purpose:** scope errors:
- a name used before it is made;
- a name made twice in one scope;
- a table used before it is loaded;
- a block variable used after `done`;
- a name never made;
- a name that is not a column in keep;
- a column that is not in the table in sort.

```text
# Phase 3 test 4: scope errors
analysis Scopes
  show total
  load shop from "items.csv" with (title text, price number, qty number)
  let total = count(shop)
  let total = 0
  let n = count(orders)
  if total > 3 then
    let bonus = 5
    show "Bonus: " + bonus
  done
  show bonus
  show profit
  keep shop where colour == "red"
  sort shop by name asc
  load orders from "items.csv" with (title text, qty number)
end
```

- **Tokens:** 79, no lexical errors.
- **Parser:** 166 steps, accept.
- **Checker:** 7 errors, so the run stops at the checker and no Python is made:

```text
Line 3: total is used before it is made on line 5.
Line 6: total is already made on line 5.
Line 7: orders is used before it is loaded on line 16.
Line 12: bonus was made inside a block on line 9 and is gone after its done.
Line 13: profit was never made. Make it first with let.
Line 14: colour is not a column of shop.
Line 15: shop has no column called name.
```

- **Screenshot:** `p3_test4_problems.jpg` (700 × 645).

### Test 5: `error_2_types.sift` (type errors)

**Purpose:** type errors:
- mean on a text column (Rule 5);
- `-` on text (Rule 4);
- a text-vs-number comparison (Rule 7);
- plot with a text y column (Rule 8);
- an assignment that changes the type (Rule 2);
- count on a column (Rule 6);
- `<` between two texts (Rule 7).

```text
# Phase 3 test 5: type errors
analysis Types
  load items from "items.csv" with (title text, price number, qty number, city text)
  let avg = mean(items.title)
  let label = "Total: " - 5
  keep items where city > 3
  plot bar items city by title
  let n = count(items)
  n = "many"
  let k = count(items.qty)
  if "a" < "b" then
  done
end
```

- **Tokens:** 73, no lexical errors.
- **Parser:** 140 steps, accept.
- **Checker:** 7 errors, so the run stops at the checker:

```text
Line 4: mean needs a number column, but title is text.
Line 5: - needs numbers on both sides, but "Total: " is text.
Line 6: city is text and 3 is a number, so they cannot be compared.
Line 7: plot needs a number column for y, but city is text.
Line 9: n holds a number, so it cannot be given text.
Line 10: count takes a table, like count(items), not a column.
Line 11: text can only be compared with == or !=, not <.
```

- **Screenshot:** `p3_test5_problems.jpg` (700 × 645).

## 10. Screenshots (`docs/phase3/screenshots/`)

All screenshots were taken with headless Microsoft Edge driven by Playwright 1.66 against `streamlit run app.py --server.headless true` (Streamlit 1.68, light theme). The viewport was 860 px wide. Each image is cropped to the part that matters and scaled to 700 px wide (JPEG, quality 92).

| File | Size | Caption |
|---|---|---|
| `p3_test1_result.jpg` | 700 × 731 | Test 1 (sample): Result area with the three printed lines, the 5-row table and the bar chart of score by name. |
| `p3_test1_python.jpg` | 700 × 349 | Test 1: Python code tab, the 14 lines of brief §5.3. |
| `p3_test1_symbols.jpg` | 700 × 348 | Test 1: Symbols tab: students (table), its 3 columns, and total, passed, avg (global). |
| `p3_test2_result.jpg` | 700 × 808 | Test 2 (weather): four printed lines, the 7-row Riyadh table and the line chart of temp_c by day. |
| `p3_test2_python.jpg` | 700 × 571 | Test 2: Python code tab, nested if/else with 4-space indents and nested str() joins (long lines wrapped). |
| `p3_test2_symbols.jpg` | 700 × 520 | Test 2: Symbols tab, with the two `note` entries in `block 1 (if, line 13)` and `block 1 (otherwise, line 20)`. |
| `p3_test3_result.jpg` | 700 × 828 | Test 3 (items): two printed lines, the 9-row table sorted by price and the bar chart of qty by title. |
| `p3_test3_python.jpg` | 700 × 348 | Test 3: Python code tab, `items["price"] >= limit` (column vs variable) and `pass` for the empty block. |
| `p3_test4_problems.jpg` | 700 × 645 | Test 4 (scope errors): "Stopped at the checker", No lexical errors, No syntax errors, then the 7 scope errors. |
| `p3_test5_problems.jpg` | 700 × 645 | Test 5 (type errors): "Stopped at the checker", then the 7 type errors. |

## 11. pytest

`python -m pytest -q` → **141 passed** (2.53 s on the last run).

| File | Tests |
|---|---|
| `tests/phase1/test_lexer.py` | 40 |
| `tests/phase2/test_parser.py` | 32 |
| `tests/phase3/test_checker.py` | 28 |
| `tests/phase3/test_codegen.py` | 11 |
| `tests/phase3/test_run.py` | 15 |
| `tests/test_smoke.py` | 15 |
| **Phase 1 / Phase 2 / Phase 3 / smoke** | **40 / 32 / 54 / 15** |

What the Phase 3 tests cover:

- **`test_checker.py`:**
  - the sample's symbol table (all five fields), and block-scope labels with nesting;
  - every scope check, passing and failing;
  - keep looking in the columns first, then the variables; sort and plot looking in the columns only;
  - load inside a block; all errors collected in one pass; one mistake giving one message;
  - the brief's four sample error messages;
  - each of the 8 rules, passing and failing (Rule 5 for each of mean, sum, min and max; Rule 1 has no failing case);
  - the two error programs' exact messages and lines.
- **`test_codegen.py`:**
  - the sample Python equal to the brief, character for character;
  - each statement form and each function; brackets and precedence; nested `str()` joins;
  - if/otherwise nesting with 4 spaces and `pass`;
  - keep without a column; a text join on a column; renamed Python names; number and text literals;
  - the Python-to-Sift line map.
- **`test_run.py`:**
  - end-to-end runs of the 3 correct programs, compared with values computed **independently with pandas** in the test (printed values, row counts, row order, chart kind and points);
  - show limited to 10 rows; error programs stopping at the checker;
  - missing column, missing file, an uploaded CSV with the same name (and one with another name ignored), a number column holding text, division by zero;
  - all six Phase 1/2 correct programs running;
  - three window tests (the sample run, a checker stop, a run error).

Two existing tests were changed (see §13, item 1).

## 12. Testing summary: all 15 test programs

| Phase | File | Expected result | Actual result |
|---|---|---|---|
| 1 | `tests/phase1/programs/correct_1_sample.sift` | 83 tokens, no lexical errors | 83 tokens, no lexical errors ✔ |
| 1 | `tests/phase1/programs/correct_2_operators.sift` | 106 tokens, no lexical errors | 106 tokens, no lexical errors ✔ |
| 1 | `tests/phase1/programs/correct_3_case.sift` | 64 tokens, no lexical errors | 64 tokens, no lexical errors ✔ |
| 1 | `tests/phase1/programs/error_1_symbols_text.sift` | 4 lexical errors: unknown `$`, unclosed text, unknown `!`, unknown `@` | 4 errors, lines 4, 5, 6, 7 ✔ |
| 1 | `tests/phase1/programs/error_2_numbers_names.sift` | 5 lexical errors: `3.4.5`, `12abc`, `12345678901`, 17-character name, `7.` | 5 errors, lines 4, 5, 6, 7, 8 ✔ |
| 2 | `tests/phase2/programs/correct_1_sample.sift` | Parsing successful | accepted in 175 steps ✔ |
| 2 | `tests/phase2/programs/correct_2_all_statements.sift` | Parsing successful, every production 1–34 used | accepted in 321 steps ✔ |
| 2 | `tests/phase2/programs/correct_3_minimal_and_edges.sift` | Parsing successful | accepted in 130 steps ✔ |
| 2 | `tests/phase2/programs/error_1_missing_where.sift` | `Line 4: I expected where, but found score.` | same message, after 26 steps ✔ |
| 2 | `tests/phase2/programs/error_2_missing_paren.sift` | `Line 4: I expected ), but found show.` | same message, after 32 steps ✔ |
| 3 | `tests/phase3/programs/correct_1_sample.sift` | brief's Python; Passed: 5 of 8, 78.4, Room to improve., 5-row table, bar chart | exactly that ✔ |
| 3 | `tests/phase3/programs/correct_2_weather.sift` | 4 printed lines matching pandas, 7-row table, line chart | matches pandas; 7 rows; line chart ✔ |
| 3 | `tests/phase3/programs/correct_3_items.sift` | 2 printed lines matching pandas, 9-row table, bar chart | matches pandas; 9 rows; bar chart ✔ |
| 3 | `tests/phase3/programs/error_1_scope.sift` | 7 scope errors (lines 3, 6, 7, 12, 13, 14, 15), stop at checker | the 7 exact messages; stopped at checker ✔ |
| 3 | `tests/phase3/programs/error_2_types.sift` | 7 type errors (lines 4, 5, 6, 7, 9, 10, 11), stop at checker | the 7 exact messages; stopped at checker ✔ |

The Phase 1 and 2 rows come from `docs/phase1/report.md` §4 and `docs/phase2/report_facts.md` §8, and were checked again on this branch.

## 13. What does not fully meet the brief, and decisions we made

1. **Two existing tests were edited:**
   - `tests/test_smoke.py` expected 4 tabs; it now expects the 5 tab names (Symbols was added).
   - In `tests/phase2/test_parser.py`, `test_window_parse_tab_for_a_correct_program` compared the whole list of green Problems lines. It now checks only the first two (`No lexical errors`, `No syntax errors`), because Phase 3 adds the checker and run lines after them.
   - No other Phase 1/2 test was changed. The scanner and parser are unchanged.
2. **The brief file.** The prompt names a PDF, but only the `.docx` brief (`Compiler Course Project Sift, a Simple Language for Data Scientists (1).docx`) was available. Section 5 was read from it.
3. **`show` and `plot` live in `sift/runtime.py`, not in `app.py`.** The brief calls them "small helpers in the window code". We keep them out of the Streamlit file so the tests can run programs without a window. They collect outputs, and `app.py` draws them with `st.dataframe` and `st.pyplot`.
4. **`pd` in the run namespace is a thin wrapper around pandas.** Only `read_csv` differs: it finds the uploaded or `data/` file, turns pandas errors into plain messages and applies the declared column types. The generated code is exactly the brief's `pd.read_csv("students.csv", usecols=[...])`.
5. **Run-time messages start with the Sift line.** We show `Line 3: students.csv has no column called hours.`; the brief's example has no line number.
6. **Extra, more specific scope messages:** "used before it is made on line N", "used before it is loaded on line N" and "was made inside a block on line N and is gone after its done". The brief's own messages ("was never made. Make it first with let.", "is not a column of", "has no column called") are used where they fit, and the brief's 4-error sample gives exactly its 4 expected lines.
7. **`load` inside an if/otherwise block is refused** by the checker. Tables belong to the global scope, and a load in a branch that does not run would leave the table missing.
8. **A table cannot be stored in a variable** (`let copy = t` is an error). Only numbers and text can be stored with `let`.
9. **A block may hide a global name** (it is a different scope, so this is not "made twice"). The generated Python renames the inner one (`x_2`) so the outer value is not overwritten.
10. **keep with no column in its condition** (e.g. `keep t where go == 1`) becomes `t = t if go == 1 else t.head(0)`. This keeps all rows or none, because `t[True]` is not valid pandas.
11. **A text join on a column inside keep** uses `.astype(str)` on the column instead of `str(...)`, because `str()` of a whole pandas column gives its printout. The brief's rule (wrap both sides in `str(...)`) is followed everywhere else.
12. **CSV headers must match the Sift column names exactly.** Sift lowercases names, so a header `City` does not match `city`. All three CSVs use lowercase headers.
13. **Number formatting comes from pandas/Python:** `mean` always gives a decimal (`30.0`), and `sum`/`min`/`max` of whole-number columns give whole numbers (`95`, `27`).
14. **The CSV uploader takes several files** (one widget), so a program can use any of them. A file is used only when its name matches the `load` file name.
15. **The "Stopped at …" line in Problems is a yellow warning box, not a red error box,** so the red boxes are exactly the errors (a Phase 1 window test counts them).
16. **Rule 1 has no failing case** (a literal always has a type). Rule 3's failing case is a table operand, because text operands fall under Rule 4.
17. **A line chart draws the points in table order.** The program should sort first, as test 2 does with `sort weather by day asc`.
18. **Screenshots** were taken with Playwright installed in a temporary virtual environment, not in `requirements.txt`.
19. **Still to do by us:** the 2–3 minute screen recording (`docs/phase3/recording_script.md`), the final report combining all phases, and the AI-tools declaration in the report (brief §7.3).
