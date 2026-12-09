# Sift — a small language for data scientists

Sift is a tiny, readable language for everyday table analysis: load a CSV with
declared column types, filter and sort it, compute counts and means, print
results, branch on a condition and draw a bar or line chart. This repository
holds a compiler for it, written in Python for our compiler course: a
hand-written scanner, a hand-written SLR(1) parser and a scope/type checker,
with a code generator that emits pandas + matplotlib code, all behind a
Streamlit window.

```
analysis Grades
  load students from "students.csv" with (name text, score number, hours number)
  keep students where score >= 60
  show "Average: " + mean(students.score)
  plot bar students score by name
end
```

See [`examples/`](examples/) for a full program and one with deliberate errors.

## Setup

Requires Python 3.11+.

```bash
python -m venv .venv
# Windows:      .venv\Scripts\activate
# macOS/Linux:  source .venv/bin/activate
pip install -r requirements.txt
```

Run the window:

```bash
streamlit run app.py
```

Scan a program from the command line (token count, token list, symbol table, lexical errors):

```bash
python -m sift.lexer examples/sample.sift
```

Run the tests:

```bash
pytest
```

## Pipeline

```
source ──► scanner ──► parser ──► checker ──► codegen ──► exec
           (tokens)    (tree)     (errors)    (Python)    (output, charts)
```

A run stops at the first phase that reports errors; the Problems tab shows them.

| Module | Phase | Role |
|---|---|---|
| `sift/tokens.py` | 1 | `TokenType`, `Token`, `KEYWORDS` |
| `sift/lexer.py` | 1 | `scan(source) -> (tokens, symbol_table, errors)` |
| `sift/grammar.py` | 2 | the 35 numbered productions, `TERMINALS`, `NONTERMINALS` |
| `sift/slr_table.py` | 2 | FIRST/FOLLOW, LR(0) item sets, ACTION/GOTO |
| `sift/parser.py` | 2 | shift-reduce driver `-> (tree, trace, error)` |
| `sift/checker.py` | 3 | scopes and type rules |
| `sift/codegen.py` | 3 | tree → Python (pandas/matplotlib) |
| `sift/runtime.py` | 3 | `show()` and `plot()` used by the generated code |
| `app.py` | 1–3 | Streamlit window |

**Course rule:** no parser or lexer generators (PLY, Lex/Flex, ANTLR,
Yacc/Bison, Lark, …). Only Python's standard library (`re` included) plus the
packages in `requirements.txt`.

## Phase checklist

### Phase 1
- [ ] Language specification (draft: [`docs/phase1/language_spec.md`](docs/phase1/language_spec.md))
- [x] Scanner
- [x] First window
- [ ] 5 tests (programs in `tests/phase1/programs/` and pytest done; screenshots still to take)
- [ ] Report (draft: [`docs/phase1/report.md`](docs/phase1/report.md))

### Phase 2
- [ ] FIRST/FOLLOW sets
- [ ] Hand-built expression automaton
- [ ] ACTION/GOTO table
- [ ] Driver with trace and tree
- [ ] Syntax errors
- [ ] 5 tests
- [ ] Report

### Phase 3
- [ ] Scopes
- [ ] Type rules
- [ ] Code generation
- [ ] Final window
- [ ] 5 tests
- [ ] Screen recording
- [ ] Final report

## Repository layout

```
sift/        compiler package
app.py       Streamlit window
data/        sample CSV data
examples/    sample Sift programs
tests/       pytest suites per phase
docs/        phase reports
```

## Team

| Name | Student ID |
|---|---|
| _Member 1_ | _ID_ |
| _Member 2_ | _ID_ |
| _Member 3_ | _ID_ |
| _Member 4 (optional)_ | _ID_ |

## AI tools declaration

_The course requires declaring all use of AI tools. List each tool, what it was
used for, and which files or report sections it affected._

- _Tool:_ …
- _Used for:_ …
- _Affected files / sections:_ …
