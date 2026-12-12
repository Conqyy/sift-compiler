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

Parse a program (trace, then "Parsing successful" and the parse tree, or the first syntax error):

```bash
python -m sift.parser examples/sample.sift
```

Rebuild the Phase 2 tables and their documents (`docs/phase2/`):

```bash
python -m sift.first_follow   # FIRST/FOLLOW sets
python -m sift.lr0_expr       # expression LR(0) automaton, step by step, and its diagram
python -m sift.slr_table      # full SLR(1) table (checks 83 states, 0 conflicts)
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
| `sift/first_follow.py` | 2 | FIRST and FOLLOW sets |
| `sift/slr_table.py` | 2 | LR(0) closure/goto/collection, ACTION/GOTO generator |
| `sift/slr_table_data.py` | 2 | the generated table the parser loads |
| `sift/lr0_expr.py` | 2 | the expression automaton, step by step |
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
- [x] Language specification (team report, Section 3; first draft in [`docs/phase1/language_spec.md`](docs/phase1/language_spec.md))
- [x] Scanner
- [x] First window
- [x] 5 tests (programs in `tests/phase1/programs/`, pytest, screenshots in `docs/phase1/screenshots/`)
- [x] Report (team report, Section 4 and Appendix A; DFA in [`docs/phase1/dfa_identifiers_numbers.png`](docs/phase1/dfa_identifiers_numbers.png))

### Phase 2
- [x] FIRST/FOLLOW sets
- [x] Hand-built expression automaton
- [x] ACTION/GOTO table
- [x] Driver with trace and tree
- [x] Syntax errors
- [x] 5 tests
- [x] Report (draft: `docs/phase2/report.md`)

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
| KHalid Abdulaziz Saleh Alluhaydan (leader) | 445009926 |
| Yousef Essam Alnahdi | 445018480 |
| Mohammad Refaat Hafiz | 445018505 |

CS445 Compilers, Section 175, Imam Mohammad Ibn Saud Islamic University.

