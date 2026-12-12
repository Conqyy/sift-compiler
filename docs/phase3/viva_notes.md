# Phase 3 viva notes

Plain-words notes so every team member can explain the Phase 3 code. Each file has what it does, then questions a strict examiner might ask, with short answers. Line numbers and messages are real (see `report_facts.md`).

## The big picture in one minute

```
scanner → parser → AST → checker → code generator → exec
```

- The **scanner** (Phase 1) makes tokens. The **parser** (Phase 2) makes a parse tree.
- Phase 3 adds:
  1. **`ast.py`** shrinks the parse tree into a small tree of statements and expressions.
  2. **`checker.py`**, with **`symbols.py`**, walks that tree once. It fills the symbol table, works out every expression's type and collects every error.
  3. If there are no errors, **`codegen.py`** writes one or two lines of Python per statement.
  4. **`runtime.py`** runs that Python with `exec`, with `pd`, `show` and `plot` ready, and collects what it shows.
  5. **`pipeline.py`** chains the phases and stops at the first one with errors. **`app.py`** shows everything.

---

## `sift/ast.py`: the abstract syntax tree

**What it does.** The parse tree has a node for every grammar symbol: `stmts`, `term`, `factor`, brackets, commas, and so on. `build(tree)` walks it once and keeps only what matters:

- **statements:** `Load`, `Let`, `Assign`, `Keep`, `Sort`, `Show`, `Plot`, `If`;
- **expressions:** `Num`, `Text`, `Name`, `BinOp`, `Aggregate`, `Count`, `Paren`;
- **conditions:** `Cond`.

Every node keeps its line. The left-recursive `stmts → stmts stmt | ε` and `cols → cols , col | col` become plain Python lists. The checker writes types and symbols onto these nodes, and the generator reads them.

**Q: Why build an AST? Couldn't you check the parse tree directly?**
A: We could, but the checker and the generator would both have to step through `expr → term → factor` chains and skip brackets and commas. The AST does that once, so both are shorter and easier to read.

**Q: How do you tell `mean(students.score)` from `count(students)`?**
A: By how many children the `factor` node has. `ID ( ID . ID )` is production 32 and has 6 children, so it becomes `Aggregate`. `ID ( ID )` is production 33 and has 4 children, so it becomes `Count`. The function name is checked later, by the checker.

**Q: Why keep `Paren` nodes?**
A: So the generated Python keeps the brackets the analyst wrote. `(a + b) * c` must stay `(a + b) * c`.

**Q: What is `written` vs `name`?**
A: `name` is lowercase, as the scanner stores it, and is used for lookup (Sift is case-insensitive). `written` is how it was typed, and is used in error messages.

---

## `sift/symbols.py`: the symbol table and scopes

**What it does.**
- **Entries.** `Symbol` holds name, kind (table/column/variable), type (number/text/table), scope and declaration line.
- **Stack of scopes.** `SymbolTable` keeps a stack: global at the bottom and one scope per open if/otherwise block on top (`open_block`, `close_block`).
- **Column scopes.** Each table also gets its own column scope (`columns[table]`).
- **Lookup.** `lookup` searches the stack from the top down. `lookup_column` searches one table's columns.
- **Closed blocks.** Entries of closed blocks are kept in `closed`, so we can say "gone after its done".
- **Python names.** `python_name` picks the name each variable gets in Python.

**Q: How is block scope implemented?**
A: When the checker reaches an `if` body, it pushes a new scope; at `done` it pops it. A `let` goes into the top scope. Lookup searches from the top down, so the innermost declaration wins. After the pop the name cannot be found any more.

**Q: Are the if body and the otherwise body the same scope?**
A: No. Each body opens its own block, so `let note` in both is allowed (test 2). The Symbols tab shows `block 1 (if, line 13)` and `block 1 (otherwise, line 20)`.

**Q: Why are columns not on the stack?**
A: A column only makes sense together with its table. The brief says sort and plot look in the table's columns only. Keep looks in the columns first and then the variables. So the checker asks for a table's column scope only at those places.

**Q: Python has no block scope. What if a block variable has the same name as a global?**
A: `python_name` gives the inner one a new name (`x` → `x_2`). Then the outer `x` is not overwritten in Python. Python keywords and the helper names (`pd`, `show`, `plot`, `len`, `str`) get `_` added.

---

## `sift/checker.py`: scope checks and the 8 type rules

**What it does.**
- **One walk.** It walks the AST once, in order, using one method per statement (`stmt_load`, `stmt_let`, …).
- **Types.** For each expression it returns a type: number, text, table, or `None` after an error.
- **Errors.** It records every error as `Line N: message` and never stops early.
- **Rule comments.** The rules are marked `# Rule 1` … `# Rule 8` in the code, and the scope checks `# Scope`.

**Q: Show me Rule 5.**
A: `Checker.aggregate`:
1. The function name must be mean, sum, min or max.
2. The table must be loaded (`table_ref`).
3. The column must be in that table (`column`).
4. The column's type must be number. Otherwise: `mean needs a number column, but city is text.`

**Q: How do you collect all errors and not get ten messages for one mistake?**
A: The checker never stops; each error is appended to a list. An expression with an error gets type `None`, and every check skips `None`. So `let avg = mean(t.score)` with no table t gives one message. Later uses of `avg` stay quiet.

**Q: How does `keep students where score >= 60` find `score`?**
A: `Checker.name` with `keep=students` looks in the columns of students first and finds the column `score` (number). It records `column_of = students` on the node, and the generator then writes `students["score"]`. If the name is not a column, it is looked up as a variable. If it is neither, the message is `score is not a column of students.`

**Q: How do you know a name is used before it is made, and not just never made?**
A: Before walking, the checker records the line of every top-level `let` and `load`. If a lookup fails and that name is declared on a later line, the message is `total is used before it is made on line 5.` If a closed block had the name, the message says it is gone after its `done`. Otherwise it is "never made".

**Q: Why does `+` give text but `-` gives an error?**
A: Rule 4. `+` with text on either side joins text (Python `str(a) + str(b)`). `- * /` have no meaning for text, so `- needs numbers on both sides, but "Total: " is text.`

**Q: Which comparisons are allowed?**
A: Rule 7, in `Checker.cond`. Two numbers can use any operator; two texts only `==` or `!=`. A text against a number is an error, and so is a table on either side.

---

## `sift/codegen.py`: Sift → Python

**What it does.**
- It turns each statement into one or two Python lines; the table is in `report_facts.md` §5.
- It reads the checker's results: `Expr.type` says whether `+` joins text, and `Name.column_of` says whether a name is a column.
- It indents if/else bodies with 4 spaces and writes `pass` for an empty body.
- `generate_lines` also returns the Sift line of each Python line.

**Q: Why does the sample give `str(str(str("Passed: ") + str(passed)) + str(" of ")) + str(total)`?**
A: `+` is left-associative, so `"Passed: " + passed + " of " + total` is `(("Passed: " + passed) + " of ") + total`. Each join writes `str(left) + str(right)`. When the left side is itself a join, it gets wrapped in another `str(...)`. That nesting is exactly the brief's output, and a test compares them character for character.

**Q: Why is the checker needed before code generation?**
A: The generator trusts the checker's types. For `a + b` it must know if either side is text, to choose `str(a) + str(b)` or `a + b`. For a name in keep it must know if it is a column (`t["c"]`) or a variable (`c`). Without the checker it would have to guess.

**Q: What does `keep t where cond` become if the condition has no column?**
A: `t = t if cond else t.head(0)`, which keeps every row or none. Plain `t[True]` is not valid pandas.

**Q: Why does `sort … desc` become `ascending=False`?**
A: pandas `sort_values` has only an `ascending` flag: `asc` is `True` and `desc` is `False`.

---

## `sift/runtime.py`: running the Python

**What it does.**
- `execute` runs the code with `exec` in a namespace that holds only `pd`, `show` and `plot`.
- `show` records text, or the first 10 rows of a table plus its row count. `plot` draws a matplotlib bar or line chart.
- `pd.read_csv` finds the file: an uploaded CSV with the same name first, then `data/`.
- It turns pandas errors into plain messages, e.g. `students.csv has no column called hours.`, and makes the columns the declared types.
- A run-time error is reported on its Sift line, using the line map.

**Q: Isn't `exec` dangerous?**
A: It runs only code our generator wrote, from a program the checker accepted. That code uses only `pd`, `show`, `plot`, `len` and `str`. Sift cannot express anything else: there are no imports, no calls to other functions and no file writes.

**Q: How do you get the Sift line of a run-time error?**
A: The code is compiled with the file name `<sift>`. We find the traceback frame from `<sift>`, take its Python line number, and look it up in the line map from `generate_lines`.

**Q: How does an uploaded CSV get used when the code says `pd.read_csv("students.csv", …)`?**
A: The `pd` in the namespace is a small wrapper around pandas. Its `read_csv` first checks the uploaded files for one called `students.csv`, then reads `data/students.csv`. Everything else in `pd` is plain pandas.

**Q: Why are `show` and `plot` not in `app.py`?**
A: So the tests can run programs without Streamlit. The helpers collect outputs (text, a table, a figure), and `app.py` draws them with `st.code`, `st.dataframe` and `st.pyplot`.

---

## `sift/pipeline.py`: the phases in order

**What it does.** `compile_and_run` calls the scanner, parser, checker, generator and run in that order. It stops at the first phase with errors and records which one in `Outcome.failed`.

**Q: Where is "stops at the first phase that finds errors" in the code?**
A: In `compile_and_run`: each phase is followed by `if errors: out.failed = "<phase>"; return out`. The window's Problems tab reads `failed` and shows "Stopped at the checker (scope and type errors)".

**Q: Why does the parser not run after lexical errors?**
A: Same as Phase 2: the token list is not trustworthy, so later phases would only report noise.

---

## `app.py`: the window

**What it does.**
- At the top: a code box, a CSV uploader and a Run button.
- Below them, the Result area: printed values, tables and charts.
- Then the tabs: Tokens, Parse, Problems, Python code and Symbols.
- Run calls `compile_and_run` and keeps the outcome in `st.session_state`, so switching tabs does not run the program again.

**Q: What does the Problems tab show for a correct program?**
A: Four green lines: No lexical errors, No syntax errors, No type or scope errors, The program ran without errors.

**Q: What happens with `students.csv` if nothing is uploaded?**
A: `data/students.csv` is used. If the file is in neither place, the message is `students.csv was not found. Upload it, or put it in the data folder.`

---

## Tests (`tests/phase3/`)

- **`test_checker.py` (28 tests):** every scope check and every type rule, the passing and the failing case. Also the symbol table, and the exact messages of both error programs.
- **`test_codegen.py` (11 tests):** the sample's Python equals the brief exactly. Also each statement form, joins, if/else nesting and `pass`.
- **`test_run.py` (15 tests):**
  - the 3 correct programs run, and their printed values and row counts are compared with values the test computes **itself** with pandas;
  - run-time errors and uploads;
  - the window.

**Q: How do you know the run gives the right answers, and not just the same answers twice?**
A: The test reads the CSV with pandas and computes the filters, counts, means, sums and sort order directly. It then compares those with what the program showed. The expected values never come from our generator.
