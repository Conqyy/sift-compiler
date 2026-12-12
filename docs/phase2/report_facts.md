# Phase 2 report facts (verified)

Everything below was produced by running the code on branch `phase2-khalid`; numbers, traces, trees and messages are copied from real output, not written by hand. Regenerate the tables with `python -m sift.first_follow`, `python -m sift.lr0_expr` and `python -m sift.slr_table`.

## 1. Terminal mapping (scanner token → grammar terminal)

The grammar uses the scanner's `TokenType` names directly as terminals, so there is one mapping in one place (`sift/grammar.py`, `terminal_of`). The parser's end marker `$` is the scanner's EOF token.

| Grammar terminal | Scanner token / lexeme | Shown in error messages as |
|---|---|---|
| `ANALYSIS` | KEYWORD: `analysis` | analysis |
| `END` | KEYWORD: `end` | end |
| `LOAD` | KEYWORD: `load` | load |
| `FROM` | KEYWORD: `from` | from |
| `WITH` | KEYWORD: `with` | with |
| `LET` | KEYWORD: `let` | let |
| `KEEP` | KEYWORD: `keep` | keep |
| `WHERE` | KEYWORD: `where` | where |
| `SORT` | KEYWORD: `sort` | sort |
| `BY` | KEYWORD: `by` | by |
| `ASC` | KEYWORD: `asc` | asc |
| `DESC` | KEYWORD: `desc` | desc |
| `SHOW` | KEYWORD: `show` | show |
| `PLOT` | KEYWORD: `plot` | plot |
| `BAR` | KEYWORD: `bar` | bar |
| `LINE` | KEYWORD: `line` | line |
| `IF` | KEYWORD: `if` | if |
| `THEN` | KEYWORD: `then` | then |
| `OTHERWISE` | KEYWORD: `otherwise` | otherwise |
| `DONE` | KEYWORD: `done` | done |
| `NUMBER_T` | KEYWORD: `number` | number |
| `TEXT_T` | KEYWORD: `text` | text |
| `ID` | IDENTIFIER: a name, e.g. `students` | a name |
| `NUMLIT` | NUMBER: a number, e.g. `60`, `78.4` | a number |
| `STRLIT` | TEXT: a text, e.g. `"students.csv"` | a text |
| `=` (ASSIGN) | OPERATOR: `=` | = |
| `RELOP` | OPERATOR: `==` `!=` `<` `>` `<=` `>=` | a comparison |
| `+` (PLUS) | OPERATOR: `+` | + |
| `-` (MINUS) | OPERATOR: `-` | - |
| `*` (STAR) | OPERATOR: `*` | * |
| `/` (SLASH) | OPERATOR: `/` | / |
| `(` (LPAREN) | DELIMITER: `(` | ( |
| `)` (RPAREN) | DELIMITER: `)` | ) |
| `,` (COMMA) | DELIMITER: `,` | , |
| `.` (DOT) | DELIMITER: `.` | . |
| `$` | EOF (added after the last token) | the end of the program |

36 terminals (35 token types + `$`), 12 non-terminals plus S', 35 productions (0–34). Keyword terminals are written in capitals in the grammar; the scanner is case-insensitive and lowercases names.

## 2. FIRST and FOLLOW

| Non-terminal | FIRST | FOLLOW |
|---|---|---|
| S' | { ANALYSIS } | { $ } |
| program | { ANALYSIS } | { $ } |
| stmts | { LOAD, LET, KEEP, SORT, SHOW, PLOT, IF, ID, ε } | { END, LOAD, LET, KEEP, SORT, SHOW, PLOT, IF, OTHERWISE, DONE, ID } |
| stmt | { LOAD, LET, KEEP, SORT, SHOW, PLOT, IF, ID } | { END, LOAD, LET, KEEP, SORT, SHOW, PLOT, IF, OTHERWISE, DONE, ID } |
| cols | { ID } | { ')', ',' } |
| col | { ID } | { ')', ',' } |
| type | { NUMBER_T, TEXT_T } | { ')', ',' } |
| order | { ASC, DESC } | { END, LOAD, LET, KEEP, SORT, SHOW, PLOT, IF, OTHERWISE, DONE, ID } |
| kind | { BAR, LINE } | { ID } |
| cond | { ID, NUMLIT, STRLIT, '(' } | { END, LOAD, LET, KEEP, SORT, SHOW, PLOT, IF, THEN, OTHERWISE, DONE, ID } |
| expr | { ID, NUMLIT, STRLIT, '(' } | { END, LOAD, LET, KEEP, SORT, SHOW, PLOT, IF, THEN, OTHERWISE, DONE, ID, RELOP, '+', '-', ')' } |
| term | { ID, NUMLIT, STRLIT, '(' } | { END, LOAD, LET, KEEP, SORT, SHOW, PLOT, IF, THEN, OTHERWISE, DONE, ID, RELOP, '+', '-', '*', '/', ')' } |
| factor | { ID, NUMLIT, STRLIT, '(' } | { END, LOAD, LET, KEEP, SORT, SHOW, PLOT, IF, THEN, OTHERWISE, DONE, ID, RELOP, '+', '-', '*', '/', ')' } |

All FOLLOW sets match the brief exactly (checked by `test_follow_sets_match_the_brief`).

**Worked example: FIRST(stmts) contains ε.** Production 3 is `stmts → ε`, so ε ∈ FIRST(stmts). Production 2 is `stmts → stmts stmt`: its FIRST starts with FIRST(stmts) minus ε, and because stmts can be empty we also add FIRST(stmt) = { LOAD, LET, KEEP, SORT, SHOW, PLOT, IF, ID } (the first terminals of productions 4–12). Result: { LOAD, LET, KEEP, SORT, SHOW, PLOT, IF, ID, ε }.

**Worked example: FOLLOW(expr).** Look at every place `expr` appears on a right side:

- `stmt → LET ID = expr`, `stmt → ID = expr`, `stmt → SHOW expr` (5, 6, 9): expr is last, so FOLLOW(stmt) ⊆ FOLLOW(expr). FOLLOW(stmt) = FIRST(stmt) (from `stmts → stmts stmt`, a stmt can follow a stmt) ∪ { END } (from 1) ∪ { DONE, OTHERWISE } (from 11, 12) = { END, DONE, OTHERWISE, LOAD, LET, ID, KEEP, SORT, SHOW, PLOT, IF }.
- `cond → expr RELOP expr` (22): RELOP follows the first expr; the second is last, so FOLLOW(cond) ⊆ FOLLOW(expr). FOLLOW(cond) = FOLLOW(stmt) (from 7) ∪ { THEN } (from 11, 12).
- `expr → expr + term`, `expr → expr - term` (23, 24): `+` and `-` follow expr.
- `factor → ( expr )` (34): `)` follows expr.

So FOLLOW(expr) = FOLLOW(stmt) ∪ { THEN, RELOP, +, -, ) }.

## 3. Expression LR(0) automaton (18 states)

Sub-grammar: S' → expr (numbered 0) and productions 23–31 and 34. Full step-by-step construction (kernel, closure and every GOTO for each state): `docs/phase2/lr0_expr.md`. Diagram: `docs/phase2/lr0_expr_goto.png` (one page; every one of the 47 GOTO transitions is its own labelled arrow, coloured by symbol; bold = kernel items, red = complete items, grey boxes = states that reduce or accept).

The brief's "about 12 states" is the textbook grammar (E → E + T | T, T → T * F | F, F → ( E ) | id). Sift adds `-` and `/` (+4 states) and NUMLIT and STRLIT next to ID (+2 states): 12 + 4 + 2 = 18.

| State | Made by | Kernel items | Reduce / accept | Transitions |
|---|---|---|---|---|
| I0 | CLOSURE({S' → . expr}) | `S' → . expr` | — | expr→I1, term→I2, factor→I3, NUMLIT→I4, STRLIT→I5, ID→I6, '('→I7 |
| I1 | GOTO(I0, expr) | `S' → expr .`<br>`expr → expr . + term`<br>`expr → expr . - term` | accept | '+'→I8, '-'→I9 |
| I2 | GOTO(I0, term) | `expr → term .`<br>`term → term . * factor`<br>`term → term . / factor` | reduce 25 | '*'→I10, '/'→I11 |
| I3 | GOTO(I0, factor) | `term → factor .` | reduce 28 | — |
| I4 | GOTO(I0, NUMLIT) | `factor → NUMLIT .` | reduce 29 | — |
| I5 | GOTO(I0, STRLIT) | `factor → STRLIT .` | reduce 30 | — |
| I6 | GOTO(I0, ID) | `factor → ID .` | reduce 31 | — |
| I7 | GOTO(I0, '(') | `factor → ( . expr )` | — | expr→I12, term→I2, factor→I3, NUMLIT→I4, STRLIT→I5, ID→I6, '('→I7 |
| I8 | GOTO(I1, '+') | `expr → expr + . term` | — | term→I13, factor→I3, NUMLIT→I4, STRLIT→I5, ID→I6, '('→I7 |
| I9 | GOTO(I1, '-') | `expr → expr - . term` | — | term→I14, factor→I3, NUMLIT→I4, STRLIT→I5, ID→I6, '('→I7 |
| I10 | GOTO(I2, '*') | `term → term * . factor` | — | factor→I15, NUMLIT→I4, STRLIT→I5, ID→I6, '('→I7 |
| I11 | GOTO(I2, '/') | `term → term / . factor` | — | factor→I16, NUMLIT→I4, STRLIT→I5, ID→I6, '('→I7 |
| I12 | GOTO(I7, expr) | `factor → ( expr . )`<br>`expr → expr . + term`<br>`expr → expr . - term` | — | ')'→I17, '+'→I8, '-'→I9 |
| I13 | GOTO(I8, term) | `expr → expr + term .`<br>`term → term . * factor`<br>`term → term . / factor` | reduce 23 | '*'→I10, '/'→I11 |
| I14 | GOTO(I9, term) | `expr → expr - term .`<br>`term → term . * factor`<br>`term → term . / factor` | reduce 24 | '*'→I10, '/'→I11 |
| I15 | GOTO(I10, factor) | `term → term * factor .` | reduce 26 | — |
| I16 | GOTO(I11, factor) | `term → term / factor .` | reduce 27 | — |
| I17 | GOTO(I12, ')') | `factor → ( expr ) .` | reduce 34 | — |

47 GOTO transitions in total. Closure items are listed per state in `docs/phase2/lr0_expr.md`.

## 4. Full SLR(1) table

- **83 states (I0–I82), 0 conflicts.** `python -m sift.slr_table` raises `TableConflict` if the count is not 83 or any cell gets two actions.
- 529 non-empty ACTION cells and 42 GOTO cells.
- Built by our own generator `sift/slr_table.py` (closure, goto, canonical collection, then: shift on a terminal after the dot; reduce A → α on every terminal in FOLLOW(A); accept on `$` for S' → program .; GOTO on non-terminals). States are numbered breadth-first from I0, symbols in the order they first appear after the dot, so the numbering is the same on every run.
- ACTION column order: `ANALYSIS` `END` `LOAD` `FROM` `WITH` `LET` `KEEP` `WHERE` `SORT` `BY` `ASC` `DESC` `SHOW` `PLOT` `BAR` `LINE` `IF` `THEN` `OTHERWISE` `DONE` `NUMBER_T` `TEXT_T` `ID` `NUMLIT` `STRLIT` `=` `RELOP` `+` `-` `*` `/` `(` `)` `,` `.` `$`.
- GOTO column order: `program` `stmts` `stmt` `cols` `col` `type` `order` `kind` `cond` `expr` `term` `factor`.
- Notation: `s5` = shift and go to state 5, `r23` = reduce by production 23, `acc` = accept, empty = error.
- Files: `sift/slr_table_data.py` (generated, loaded by the parser; a test checks it equals a fresh build), `docs/phase2/action_goto.csv`, `docs/phase2/action_goto.md` (table plus the items of every state).

### Row 1: I4, several shifts and a goto

Items:

- `program → ANALYSIS ID stmts . END`
- `stmts → stmts . stmt`
- `stmt → . LOAD ID FROM STRLIT WITH ( cols )`
- `stmt → . LET ID = expr`
- `stmt → . ID = expr`
- `stmt → . KEEP ID WHERE cond`
- `stmt → . SORT ID BY ID order`
- `stmt → . SHOW expr`
- `stmt → . PLOT kind ID ID BY ID`
- `stmt → . IF cond THEN stmts DONE`
- `stmt → . IF cond THEN stmts OTHERWISE stmts DONE`

ACTION: END = `s5`, LOAD = `s7`, LET = `s8`, KEEP = `s10`, SORT = `s11`, SHOW = `s12`, PLOT = `s13`, IF = `s14`, ID = `s9`

GOTO: stmt = 6

Why: I4 is reached after `ANALYSIS ID stmts`. The dot is before `END` and before `stmt`, so the closure adds the start of every statement (productions 4–12). Each terminal after a dot gets a shift: END → I5, LOAD → I7, LET → I8, ID → I9, KEEP → I10, SORT → I11, SHOW → I12, PLOT → I13, IF → I14. The non-terminal `stmt` after the dot gives GOTO(I4, stmt) = I6, where `stmts → stmts stmt .` is reduced. There is no complete item, so no reduce entries.

### Row 2: I3, reducing stmts → ε (production 3) on FOLLOW(stmts)

Items:

- `program → ANALYSIS ID . stmts END`
- `stmts → . stmts stmt`
- `stmts → .`

ACTION: END = `r3`, LOAD = `r3`, LET = `r3`, KEEP = `r3`, SORT = `r3`, SHOW = `r3`, PLOT = `r3`, IF = `r3`, OTHERWISE = `r3`, DONE = `r3`, ID = `r3`

GOTO: stmts = 4

Why: after `ANALYSIS ID` the dot is before `stmts`, so the closure adds `stmts → . stmts stmt` and `stmts → .`. The second item is complete (an ε production is complete as soon as it starts). SLR puts `r3` under every terminal in FOLLOW(stmts) = { END, LOAD, LET, KEEP, SORT, SHOW, PLOT, IF, OTHERWISE, DONE, ID } and nowhere else. Even an empty program (`analysis a end`) first reduces an empty stmts here and then goes to I4 through GOTO(I3, stmts) = 4. I44 (after THEN) and I67 (after OTHERWISE) have the same `r3` row.

### Row 3: I25, choosing between factor → ID (31) and a function call (32, 33)

Items:

- `factor → ID .`
- `factor → ID . ( ID . ID )`
- `factor → ID . ( ID )`

ACTION: END = `r31`, LOAD = `r31`, LET = `r31`, KEEP = `r31`, SORT = `r31`, SHOW = `r31`, PLOT = `r31`, IF = `r31`, THEN = `r31`, OTHERWISE = `r31`, DONE = `r31`, ID = `r31`, RELOP = `r31`, '+' = `r31`, '-' = `r31`, '*' = `r31`, '/' = `r31`, '(' = `s41`, ')' = `r31`

GOTO: none

Why: after an ID inside an expression the parser cannot yet tell `score` from `mean(students.score)`. `factor → ID .` is complete, so `r31` goes under every terminal in FOLLOW(factor). The two call items have `(` after the dot, so `(` gets `s41`. `(` is not in FOLLOW(factor), so the shift and the reduce never meet in the same cell: one token of lookahead decides.

Alternative row of the same kind: I57 decides between `IF … THEN stmts DONE` (11) and `IF … THEN stmts OTHERWISE stmts DONE` (12): `DONE` = `s66`, `OTHERWISE` = `s67`, and the statement keywords and ID shift to start another statement (GOTO(I57, stmt) = 6).

## 5. The driver (`sift/parser.py`)

The parser is a loop over the table, with two stacks that grow and shrink together: `states` (starting with state 0) and `nodes` (one parse-tree node per grammar symbol, so the trace's Stack column is the two interleaved, e.g. `0 ANALYSIS 2 ID 3`). Each step looks up ACTION[top state][current terminal]. A shift `sN` makes a leaf from the token, pushes it and state N, and moves to the next token. A reduce `rN` pops |rhs| nodes and states, makes a node for the left side with the popped nodes as children (for production 3 the node gets a single ε child), and pushes it with GOTO[new top][lhs]. `acc` ends with the `program` node as the tree. An empty cell stops at the first syntax error. The message lists the terminals that could really come next: for each terminal, `can_shift` replays the table's reduces on a copy of the stack as it was when the bad token was first seen, and keeps the terminal if it ends in a shift or accept (this removes terminals that SLR's reduce-on-FOLLOW would otherwise add). They are shown in table column order, keywords in lowercase, symbols as typed, ID as "a name", NUMLIT "a number", STRLIT "a text", RELOP "a comparison"; the found token is shown as the user typed it (or "the end of the program"), and the line is where the missing token belongs (the line of the token before the bad one). If the scanner reports errors, the parser does not run.

Main loop (40 lines, docstring and blank lines removed):

```python
def parse(tokens: list[Token]) -> tuple[Node | None, list[TraceRow], str | None]:
    states: list[int] = [0]
    nodes: list[Node] = []
    trace: list[TraceRow] = []
    pos = 0
    before_token = list(states)  # the state stack when the current token was first seen
    while True:
        state = states[-1]
        token = tokens[pos]
        terminal = terminal_of(token)
        entry = ACTION[state].get(terminal)
        step = len(trace) + 1
        stack_text = stack_string(states, nodes)
        input_text = input_string(tokens, pos)
        if entry is None:                                   # error
            trace.append(TraceRow(step, stack_text, input_text, "error"))
            return None, trace, syntax_error(before_token, tokens, pos)
        if entry == "acc":                                  # accept
            trace.append(TraceRow(step, stack_text, input_text, "accept"))
            return nodes[0], trace, None
        number = int(entry[1:])
        if entry[0] == "s":                                 # shift
            trace.append(TraceRow(step, stack_text, input_text, f"shift {number}"))
            nodes.append(Node(terminal, token=token))
            states.append(number)
            pos += 1
            before_token = list(states)
        else:                                               # reduce
            lhs, rhs = PRODUCTIONS[number]
            trace.append(TraceRow(step, stack_text, input_text,
                                  f"reduce {number}: {production_text(number)}"))
            k = len(rhs)
            if k:
                children = nodes[-k:]
                del nodes[-k:]
                del states[-k:]
            else:
                children = [Node("ε")]                      # stmts -> ε
            nodes.append(Node(lhs, children))
            states.append(GOTO[states[-1]][lhs])
```

## 6. Complete trace of a tiny program

Program: `analysis t show 1 + 2 * 3 end` (9 tokens, 22 steps). Steps 11–17 show precedence: after `+` the parser keeps `term` on the stack and shifts `*` (step 13) instead of reducing `expr → expr + term`, because `*` is not in FOLLOW(expr); `2 * 3` is reduced first (step 16) and then `1 + (2 * 3)` (step 17).

| Step | Stack | Input | Action |
|---|---|---|---|
| 1 | `0` | `ANALYSIS ID SHOW NUMLIT + NUMLIT … $` | shift 2 |
| 2 | `0 ANALYSIS 2` | `ID SHOW NUMLIT + NUMLIT * … $` | shift 3 |
| 3 | `0 ANALYSIS 2 ID 3` | `SHOW NUMLIT + NUMLIT * NUMLIT … $` | reduce 3: stmts → ε |
| 4 | `0 ANALYSIS 2 ID 3 stmts 4` | `SHOW NUMLIT + NUMLIT * NUMLIT … $` | shift 12 |
| 5 | `0 ANALYSIS 2 ID 3 stmts 4 SHOW 12` | `NUMLIT + NUMLIT * NUMLIT END $` | shift 23 |
| 6 | `0 ANALYSIS 2 ID 3 stmts 4 SHOW 12 NUMLIT 23` | `+ NUMLIT * NUMLIT END $` | reduce 29: factor → NUMLIT |
| 7 | `0 ANALYSIS 2 ID 3 stmts 4 SHOW 12 factor 22` | `+ NUMLIT * NUMLIT END $` | reduce 28: term → factor |
| 8 | `0 ANALYSIS 2 ID 3 stmts 4 SHOW 12 term 21` | `+ NUMLIT * NUMLIT END $` | reduce 25: expr → term |
| 9 | `0 ANALYSIS 2 ID 3 stmts 4 SHOW 12 expr 20` | `+ NUMLIT * NUMLIT END $` | shift 37 |
| 10 | `0 ANALYSIS 2 ID 3 stmts 4 SHOW 12 expr 20 + 37` | `NUMLIT * NUMLIT END $` | shift 23 |
| 11 | `0 ANALYSIS 2 ID 3 stmts 4 SHOW 12 expr 20 + 37 NUMLIT 23` | `* NUMLIT END $` | reduce 29: factor → NUMLIT |
| 12 | `0 ANALYSIS 2 ID 3 stmts 4 SHOW 12 expr 20 + 37 factor 22` | `* NUMLIT END $` | reduce 28: term → factor |
| 13 | `0 ANALYSIS 2 ID 3 stmts 4 SHOW 12 expr 20 + 37 term 50` | `* NUMLIT END $` | shift 39 |
| 14 | `0 ANALYSIS 2 ID 3 stmts 4 SHOW 12 expr 20 + 37 term 50 * 39` | `NUMLIT END $` | shift 23 |
| 15 | `0 ANALYSIS 2 ID 3 stmts 4 SHOW 12 expr 20 + 37 term 50 * 39 NUMLIT 23` | `END $` | reduce 29: factor → NUMLIT |
| 16 | `0 ANALYSIS 2 ID 3 stmts 4 SHOW 12 expr 20 + 37 term 50 * 39 factor 52` | `END $` | reduce 26: term → term * factor |
| 17 | `0 ANALYSIS 2 ID 3 stmts 4 SHOW 12 expr 20 + 37 term 50` | `END $` | reduce 23: expr → expr + term |
| 18 | `0 ANALYSIS 2 ID 3 stmts 4 SHOW 12 expr 20` | `END $` | reduce 9: stmt → SHOW expr |
| 19 | `0 ANALYSIS 2 ID 3 stmts 4 stmt 6` | `END $` | reduce 2: stmts → stmts stmt |
| 20 | `0 ANALYSIS 2 ID 3 stmts 4` | `END $` | shift 5 |
| 21 | `0 ANALYSIS 2 ID 3 stmts 4 END 5` | `$` | reduce 1: program → ANALYSIS ID stmts END |
| 22 | `0 program 1` | `$` | accept |

Parsing successful. Tree:

```
program
  ANALYSIS (analysis)
  ID (t)
  stmts
    stmts
      ε
    stmt
      SHOW (show)
      expr
        expr
          term
            factor
              NUMLIT (1)
        '+'
        term
          term
            factor
              NUMLIT (2)
          '*'
          factor
            NUMLIT (3)
  END (end)
```

## 7. The sample program

`tests/phase2/programs/correct_1_sample.sift` (same as `examples/sample.sift`): 83 tokens, **175 steps**, ends with accept and "Parsing successful".

First 10 rows:

| Step | Stack | Input | Action |
|---|---|---|---|
| 1 | `0` | `ANALYSIS ID LOAD ID FROM STRLIT … $` | shift 2 |
| 2 | `0 ANALYSIS 2` | `ID LOAD ID FROM STRLIT WITH … $` | shift 3 |
| 3 | `0 ANALYSIS 2 ID 3` | `LOAD ID FROM STRLIT WITH ( … $` | reduce 3: stmts → ε |
| 4 | `0 ANALYSIS 2 ID 3 stmts 4` | `LOAD ID FROM STRLIT WITH ( … $` | shift 7 |
| 5 | `0 ANALYSIS 2 ID 3 stmts 4 LOAD 7` | `ID FROM STRLIT WITH ( ID … $` | shift 15 |
| 6 | `0 ANALYSIS 2 ID 3 stmts 4 LOAD 7 ID 15` | `FROM STRLIT WITH ( ID TEXT_T … $` | shift 32 |
| 7 | `0 ANALYSIS 2 ID 3 stmts 4 LOAD 7 ID 15 FROM 32` | `STRLIT WITH ( ID TEXT_T , … $` | shift 46 |
| 8 | `0 ANALYSIS 2 ID 3 stmts 4 LOAD 7 ID 15 FROM 32 STRLIT 46` | `WITH ( ID TEXT_T , ID … $` | shift 59 |
| 9 | `0 ANALYSIS 2 ID 3 stmts 4 LOAD 7 ID 15 FROM 32 STRLIT 46 WITH 59` | `( ID TEXT_T , ID NUMBER_T … $` | shift 68 |
| 10 | `0 ANALYSIS 2 ID 3 stmts 4 LOAD 7 ID 15 FROM 32 STRLIT 46 WITH 59 ( 68` | `ID TEXT_T , ID NUMBER_T , … $` | shift 74 |

Last 5 rows:

| Step | Stack | Input | Action |
|---|---|---|---|
| 171 | `0 ANALYSIS 2 ID 3 stmts 4 PLOT 13 kind 27 ID 43 ID 56 BY 65 ID 70` | `END $` | reduce 10: stmt → PLOT kind ID ID BY ID |
| 172 | `0 ANALYSIS 2 ID 3 stmts 4 stmt 6` | `END $` | reduce 2: stmts → stmts stmt |
| 173 | `0 ANALYSIS 2 ID 3 stmts 4` | `END $` | shift 5 |
| 174 | `0 ANALYSIS 2 ID 3 stmts 4 END 5` | `$` | reduce 1: program → ANALYSIS ID stmts END |
| 175 | `0 program 1` | `$` | accept |

Full tree (177 lines):

```
program
  ANALYSIS (analysis)
  ID (Grades)
  stmts
    stmts
      stmts
        stmts
          stmts
            stmts
              stmts
                stmts
                  stmts
                    stmts
                      stmts
                        stmts
                          ε
                        stmt
                          LOAD (load)
                          ID (students)
                          FROM (from)
                          STRLIT ("students.csv")
                          WITH (with)
                          '('
                          cols
                            cols
                              cols
                                col
                                  ID (name)
                                  type
                                    TEXT_T (text)
                              ','
                              col
                                ID (score)
                                type
                                  NUMBER_T (number)
                            ','
                            col
                              ID (hours)
                              type
                                NUMBER_T (number)
                          ')'
                      stmt
                        LET (let)
                        ID (total)
                        '='
                        expr
                          term
                            factor
                              ID (count)
                              '('
                              ID (students)
                              ')'
                    stmt
                      KEEP (keep)
                      ID (students)
                      WHERE (where)
                      cond
                        expr
                          term
                            factor
                              ID (score)
                        RELOP (>=)
                        expr
                          term
                            factor
                              NUMLIT (60)
                  stmt
                    LET (let)
                    ID (passed)
                    '='
                    expr
                      term
                        factor
                          ID (count)
                          '('
                          ID (students)
                          ')'
                stmt
                  LET (let)
                  ID (avg)
                  '='
                  expr
                    term
                      factor
                        ID (mean)
                        '('
                        ID (students)
                        '.'
                        ID (score)
                        ')'
              stmt
                SHOW (show)
                expr
                  expr
                    expr
                      expr
                        term
                          factor
                            STRLIT ("Passed: ")
                      '+'
                      term
                        factor
                          ID (passed)
                    '+'
                    term
                      factor
                        STRLIT (" of ")
                  '+'
                  term
                    factor
                      ID (total)
            stmt
              SHOW (show)
              expr
                expr
                  term
                    factor
                      STRLIT ("Average score of passing students: ")
                '+'
                term
                  factor
                    ID (avg)
          stmt
            IF (if)
            cond
              expr
                term
                  factor
                    ID (avg)
              RELOP (>)
              expr
                term
                  factor
                    NUMLIT (80)
            THEN (then)
            stmts
              stmts
                ε
              stmt
                SHOW (show)
                expr
                  term
                    factor
                      STRLIT ("Great class!")
            OTHERWISE (otherwise)
            stmts
              stmts
                ε
              stmt
                SHOW (show)
                expr
                  term
                    factor
                      STRLIT ("Room to improve.")
            DONE (done)
        stmt
          SORT (sort)
          ID (students)
          BY (by)
          ID (score)
          order
            DESC (desc)
      stmt
        SHOW (show)
        expr
          term
            factor
              ID (students)
    stmt
      PLOT (plot)
      kind
        BAR (bar)
      ID (students)
      ID (score)
      BY (by)
      ID (name)
  END (end)
```

## 8. The five test programs

### Test 1: `tests/phase2/programs/correct_1_sample.sift`

Purpose: The PDF sample program: load, let with count/mean, keep, show with text joins, if … otherwise … done, sort desc, show a table, plot bar.

```text
# Who passed, and how hard did they study?
analysis Grades
  load students from "students.csv" with (name text, score number, hours number)
  let total = count(students)
  keep students where score >= 60
  let passed = count(students)
  let avg = mean(students.score)
  show "Passed: " + passed + " of " + total
  show "Average score of passing students: " + avg
  if avg > 80 then
    show "Great class!"
  otherwise
    show "Room to improve."
  done
  sort students by score desc
  show students
  plot bar students score by name
end
```

Result: accepted, Parsing successful, 175 steps (83 tokens, no lexical errors).

### Test 2: `tests/phase2/programs/correct_2_all_statements.sift`

Purpose: Every statement and every production 1–34: load with four columns of both types, let, assignment, keep, sort asc and desc, show, plot bar and line, if with and without otherwise, a nested if, empty if and otherwise bodies, all five functions (mean, sum, min, max, count; both call forms), `(a + b) * c / 2 - 1`, and a text join. A test checks that the trace reduces by every production 1–34.

```text
# Phase 2 test 2: every statement and every production
analysis Shop
  load items from "items.csv" with (title text, price number, qty number, city text)
  let a = 4
  let b = 6
  let c = 3
  let mix = (a + b) * c / 2 - 1
  mix = mix + 1
  let avg = mean(items.price)
  let total = sum(items.qty)
  let low = min(items.price)
  let high = max(items.price)
  let n = count(items)
  let label = "Items: " + n
  keep items where price >= low
  sort items by price asc
  sort items by qty desc
  show label
  show items
  if total > 100 then
    if avg < 50 then
      show "Busy and cheap"
    otherwise
      show "Busy"
    done
  otherwise
  done
  if n == 0 then
  done
  plot bar items qty by title
  plot line items price by city
end
```

Result: accepted, Parsing successful, 321 steps (157 tokens, no lexical errors).

### Test 3: `tests/phase2/programs/correct_3_minimal_and_edges.sift`

Purpose: Edge cases: nested brackets `((((7))))`, left associativity (`1 - 2 - 3`, `8 / 4 / 2`), text + text, assignment to a name, a bracketed condition with `!=` and an if whose both bodies are empty.

```text
# Phase 2 test 3: smallest shapes and edge cases
analysis Edges
  show ((((7))))
  show 1 - 2 - 3
  show 8 / 4 / 2
  show "a" + "b"
  let x = 1
  x = x * 2
  if (1 + 2) * 3 != 9 then
  otherwise
  done
end
```

Result: accepted, Parsing successful, 130 steps (51 tokens, no lexical errors).

### Test 4: `tests/phase2/programs/error_1_missing_where.sift`

Purpose: Syntax error: `where` missing after the table name in keep.

```text
# Phase 2 test 4: "where" is missing after the table name
analysis Grades
  load students from "students.csv" with (name text, score number)
  keep students score >= 60
  show students
end
```

Result: rejected after 26 steps: `Line 4: I expected where, but found score.` (22 tokens, no lexical errors).

### Test 5: `tests/phase2/programs/error_2_missing_paren.sift`

Purpose: Syntax error of a different kind: the closing bracket of a function call is missing at the end of line 4. The parser notices at `show` on line 5, but reports line 4, where the bracket belongs.

```text
# Phase 2 test 5: the closing bracket of a function call is missing
analysis Grades
  load students from "students.csv" with (name text, score number)
  let avg = mean(students.score
  show avg
end
```

Result: rejected after 32 steps: `Line 4: I expected ), but found show.` (25 tokens, no lexical errors).

## 9. Screenshots (`docs/phase2/screenshots/`, 800 × 945, browser spell-check off)

| File | Caption |
|---|---|
| `p2_test1_trace.jpg` | Test 1 (sample): Parse tab, top of the trace (steps 1–7), Parsing successful and the start of the tree, program in the editor. |
| `p2_test1_tree.jpg` | Test 1 (sample): end of the trace (steps 168–175, accept), Parsing successful and the top of the parse tree. |
| `p2_test2.jpg` | Test 2 (all statements): Parse tab, trace and Parsing successful. |
| `p2_test3.jpg` | Test 3 (edge cases): Parse tab, trace starting with the nested brackets, Parsing successful. |
| `p2_test4.jpg` | Test 4 (missing where): Problems tab, No lexical errors and "Line 4: I expected where, but found score." |
| `p2_test5.jpg` | Test 5 (missing bracket): Problems tab, No lexical errors and "Line 4: I expected ), but found show." |

## 10. Tests

`python -m pytest -q` → **87 passed in 1.70s**

| File | Tests |
|---|---|
| `tests/phase1/test_lexer.py` | 40 |
| `tests/phase2/test_parser.py` | 32 |
| `tests/test_smoke.py` | 15 |

Phase 2 tests cover: FOLLOW sets equal to the brief, FIRST sets, 18 expression states, 83 states and 0 conflicts, the stored table equal to a fresh build, the table notation, the three correct programs (accepted, exact step counts), the two error programs (exact messages), every production used by test 2, eight more exact error messages, the tiny program's trace and precedence, the cut Input column, the sample tree's root and nodes, left associativity, the command-line tool, and three window tests (Parse tab for a correct program, the syntax error in Problems and Parse, no parsing after lexical errors).

## 11. Differences from the brief and things to double-check

1. **Expected set.** The brief defines it as the terminals with a non-error ACTION in the error state. With plain SLR that state is often reached only after reduces on FOLLOW, so a missing `then` would give just "I expected then" and some messages would list terminals that cannot come next. We compute the set from the stack as it was when the bad token was first seen, keeping each terminal the table would really shift there (`can_shift`). This gives the brief's own example: `if 1 > 2` / `show 3` → "Line 2: I expected then, +, -, * or /, but found show." For the five test programs the messages are the same either way.
2. **Line number** is where the missing token belongs: the line of the last token before the bad one. Test 5's bracket is missing at the end of line 4, so the message says line 4 although `show` is on line 5. When both are on the same line (test 4) this is simply that line.
3. **Names as typed.** The scanner still lowercases names and keywords in the token's lexeme (Sift is case-insensitive, and the Tokens tab and symbol table are unchanged from Phase 1), but each token also keeps its spelling, which the tree (`ID (Grades)`) and error messages (`but found Score`) show.
4. **Expression automaton has 18 states**, as the brief says; its "about 12" is the textbook grammar (section 3).
5. **Diagram** is drawn with matplotlib because Graphviz is not installed; all 47 transitions are arrows. `python -m sift.lr0_expr` redraws it.
6. **Error program choice:** error 2 is a missing closing bracket (the brief allows then, done or `)`).
7. **The Parse tab also shows the syntax error** (red box under the trace) besides the Problems tab.
8. **Trace Input column** shows 6 terminals then `… $` to fit the window.
9. Double-check before submitting: the state numbers quoted in the report (I3, I4, I25, I57) match `action_goto.md`, and the screenshots are the current window.
