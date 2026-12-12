# Phase 2 Report: SLR(1) Parser

_Draft. Individual assignment. All numbers, messages and traces below come from real runs; the
full versions are in `report_facts.md`._

| Name | Student ID |
|---|---|
| KHalid Abdulaziz Saleh Alluhaydan | 445009926 |

CS445 Compilers, Section 175, Imam Mohammad Ibn Saud Islamic University.

## 1. What the parser does

The parser reads the tokens from the Phase 1 scanner and checks them against the Sift grammar
(35 productions). It uses an SLR(1) table that is built by our own generator, with no parser
library.

For a correct program, the window's Parse tab shows three things:
- the trace (step, stack, remaining input, action),
- "Parsing successful",
- the parse tree as indented text.

For a wrong program, the parser stops at the first syntax error. The message names what was
expected and what was found, for example `Line 4: I expected where, but found score.`

Run goes scanner → parser and stops at the first phase that reports errors. If the scanner finds
errors, the parser does not run.

| File | Role |
|---|---|
| `sift/grammar.py` | productions, terminals, non-terminals, terminal mapping |
| `sift/first_follow.py` | FIRST and FOLLOW sets |
| `sift/slr_table.py` | LR(0) closure/goto, canonical collection, ACTION/GOTO generator |
| `sift/slr_table_data.py` | the generated table the parser loads |
| `sift/lr0_expr.py` | expression automaton, step by step, and its diagram |
| `sift/parser.py` | driver, trace, tree, error messages, CLI |
| `app.py` | Parse and Problems tabs |

## 2. Terminals and grammar

The grammar uses the scanner's token names as terminals: `ANALYSIS`, `LOAD`, `ID`, `NUMLIT`,
`RELOP`, `PLUS`, … The end of input `$` is the scanner's EOF token. So the mapping lives in one
place (`terminal_of` in `sift/grammar.py`).

There are 36 terminals (35 token types and `$`), 12 non-terminals plus S', and productions 0–34. Production 0 is the
augmented start `S' → program`. The full table is in `report_facts.md` §1.

## 3. FIRST and FOLLOW

`sift/first_follow.py` computes both sets by repeating the textbook rules until nothing changes.
The results are in `first_follow.md`, and every FOLLOW set matches the expected sets.

| Non-terminal | FOLLOW |
|---|---|
| program | { $ } |
| stmts, stmt, order | { END, DONE, OTHERWISE, LOAD, LET, ID, KEEP, SORT, SHOW, PLOT, IF } |
| cols, col, type | { `,` `)` } |
| kind | { ID } |
| cond | FOLLOW(stmt) ∪ { THEN } |
| expr | FOLLOW(stmt) ∪ { THEN, RELOP, `+`, `-`, `)` } |
| term, factor | FOLLOW(expr) ∪ { `*`, `/` } |

**FIRST(stmts).** `stmts → ε` gives ε. Because stmts can be empty, `stmts → stmts stmt` adds
FIRST(stmt) = { LOAD, LET, KEEP, SORT, SHOW, PLOT, IF, ID }.

**FOLLOW(expr).** Look at every place expr appears on a right side:
- expr ends `LET ID = expr`, `ID = expr` and `SHOW expr`, which adds FOLLOW(stmt);
- expr ends `cond → expr RELOP expr`, which adds FOLLOW(cond), and that brings in THEN;
- RELOP follows the first expr in production 22;
- `+` and `-` follow expr in productions 23–24;
- `)` follows expr in production 34.

## 4. The expression automaton (by hand)

For the sub-grammar S' → expr with productions 23–31 and 34, the canonical LR(0) collection is
built step by step in `lr0_expr.md`:
- I0 = CLOSURE({S' → . expr}).
- For each state: its kernel items, the items its closure adds, and every transition, written as
  `GOTO(I0, term) = I2`.
- States are numbered breadth-first, with symbols in the order they appear after the dot.

There are **18 states (I0–I17)**. The textbook E/T/F grammar has 12. Sift adds `-` and `/`
(4 more states) and two more literals, NUMLIT and STRLIT (2 more): 12 + 4 + 2 = 18.

Examples:
- I1 = GOTO(I0, expr) holds the accept item `S' → expr .`.
- I12 = GOTO(I7, expr) holds `factor → ( expr . )`, and its `)` leads to I17,
  `factor → ( expr ) .`.

![Expression LR(0) automaton](lr0_expr_goto.png)

_Figure 1. The 18 states and all 47 GOTO transitions. Bold items are kernel items, red items are
complete, and grey boxes reduce or accept. Arrows are coloured by symbol._

## 5. The SLR(1) table

`python -m sift.slr_table` builds the canonical collection for the whole grammar and fills the
table:
- an item `A → α . a β` with terminal a gives **shift**;
- a complete item `A → α .` gives **reduce** under every terminal in FOLLOW(A);
- `S' → program .` gives **accept** on `$`;
- a non-terminal after a dot gives **GOTO**.

The result has **83 states and 0 conflicts**. The generator stops with an error if either number
is different.

The table is saved in three forms:
- `sift/slr_table_data.py`, which the parser loads (a test checks it equals a fresh build);
- `action_goto.csv`;
- `action_goto.md`, which also lists every state's items.

Entries are written `s5`, `r23` and `acc`; GOTO entries are state numbers.

Three rows show how the table works:

- **I4: several shifts and a GOTO.** I4 is reached after `ANALYSIS ID stmts`, so the dot is
  before `END` or before a statement. It shifts END → 5, LOAD → 7, LET → 8, ID → 9, KEEP → 10,
  SORT → 11, SHOW → 12, PLOT → 13 and IF → 14, and has GOTO stmt = 6. There is no complete item,
  so there are no reduces.
- **I3: reducing stmts → ε (production 3).** After `ANALYSIS ID`, the closure adds `stmts → .`,
  which is complete at once. `r3` is placed under exactly FOLLOW(stmts): END, LOAD, LET, KEEP,
  SORT, SHOW, PLOT, IF, OTHERWISE, DONE and ID. GOTO stmts = 4.
- **I25: a name or a function call.** I25 holds `factor → ID .`, `factor → ID . ( ID . ID )` and
  `factor → ID . ( ID )`. On `(` it shifts to 41. On the rest of FOLLOW(factor) it reduces by 31.
  `(` is not in FOLLOW(factor), so one token decides. I57 makes the same kind of choice for
  `if`: DONE → 66 (production 11) and OTHERWISE → 67 (production 12).

## 6. The driver

`sift/parser.py` keeps two stacks: the states, starting with 0, and one tree node for each
grammar symbol. Each step looks up ACTION[top state, current terminal]:
- **shift** pushes a leaf for the token and the new state, then reads on;
- **reduce n** pops |rhs| entries, builds a node for the left side (with an ε child for
  production 3) and pushes GOTO[new top, lhs];
- **accept** returns the `program` node;
- **an empty cell** is a syntax error, and the parser stops there.

The trace's Stack column shows the two stacks interleaved (`0 ANALYSIS 2 ID 3 stmts 4`). The Input
column shows the next six terminals, then `… $`.

**Error messages.** The expected list holds the terminals that could really come next. The parser
remembers the stack from when the bad token was first seen. For each terminal, it replays the
table's reduces on a copy of that stack and keeps the terminal if this ends in a shift. Plain SLR
would reduce on FOLLOW first and report a later state. For a missing `then`, that would say only
"I expected then".

The message is written like this:
- keywords in lowercase and symbols as typed;
- ID is "a name", NUMLIT "a number", STRLIT "a text", RELOP "a comparison";
- the found token is shown as it was typed;
- the line is where the missing token belongs.

Example: `Line 2: I expected then, +, -, * or /, but found show.`

**Tiny example.** `analysis t show 1 + 2 * 3 end` takes 22 steps. After `+`, the parser has
`term` on the stack and sees `*`. It shifts instead of reducing `expr → expr + term`, because `*`
is not in FOLLOW(expr). So `2 * 3` is reduced first (step 16), then `1 + …` (step 17). This is how
`*` binds tighter than `+`. The full trace and tree are in `report_facts.md` §6.

## 7. Tests

| # | Program | Purpose | Result |
|---|---|---|---|
| 1 | `correct_1_sample.sift` | the PDF sample | accepted, 175 steps |
| 2 | `correct_2_all_statements.sift` | every statement and every production 1–34 | accepted, 321 steps |
| 3 | `correct_3_minimal_and_edges.sift` | nested brackets, left associativity, empty if bodies | accepted, 130 steps |
| 4 | `error_1_missing_where.sift` | `keep students score >= 60` | `Line 4: I expected where, but found score.` |
| 5 | `error_2_missing_paren.sift` | `mean(students.score` with no `)` | `Line 4: I expected ), but found show.` |

![Test 1: top of the trace](screenshots/p2_test1_trace.jpg)

_Figure 2. Test 1: the start of the trace for the sample program._

![Test 1: end of the trace and the tree](screenshots/p2_test1_tree.jpg)

_Figure 3. Test 1: accept at step 175, "Parsing successful" and the parse tree._

![Test 2](screenshots/p2_test2.jpg)

_Figure 4. Test 2: every statement, parsed successfully._

![Test 3](screenshots/p2_test3.jpg)

_Figure 5. Test 3: edge cases, parsed successfully._

![Test 4](screenshots/p2_test4.jpg)

_Figure 6. Test 4: the missing `where` in the Problems tab._

![Test 5](screenshots/p2_test5.jpg)

_Figure 7. Test 5: the missing `)` in the Problems tab._

The automated suite (`pytest`) passes. Besides the five programs, it checks:
- the FOLLOW sets;
- 18 expression states, and 83 states with 0 conflicts;
- that the stored table equals a fresh build;
- that every production is used by test 2;
- ten more exact error messages;
- precedence and left associativity in the tree;
- the command-line tool;
- the window's Parse and Problems tabs.

All Phase 1 tests still pass.

## 8. How to reproduce

```
python -m sift.first_follow      # FIRST/FOLLOW  -> docs/phase2/first_follow.md
python -m sift.lr0_expr          # 18 states     -> lr0_expr.md, lr0_expr_goto.png
python -m sift.slr_table         # 83 states, 0 conflicts -> slr_table_data.py, action_goto.*
python -m sift.parser examples/sample.sift
streamlit run app.py
pytest
```
