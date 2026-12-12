# Phase 2 viva notes

Short notes for explaining the parser in the oral exam. Every state number and table entry here is
from the real generated table (`docs/phase2/action_goto.md`).

## How SLR(1) works in this code

1. **Grammar** (`sift/grammar.py`): 35 productions, numbered 0–34. Production 0 is the augmented
   start `S' → program`. Terminals are the scanner's token names (`LOAD`, `ID`, `PLUS`, …) plus `$`.
2. **Items**: an LR(0) item is a pair (production number, dot position). `(23, 1)` is
   `expr → expr . + term`.
3. **CLOSURE** (`slr_table.closure`): start from the kernel items; whenever a non-terminal B is right
   after a dot, add `B → . γ` for every B-production; repeat until nothing new is added.
4. **GOTO** (`slr_table.goto`): move the dot over symbol X in every item that has X after the dot,
   then take the closure.
5. **Canonical collection** (`slr_table.canonical_collection`): I0 = CLOSURE({S' → . program}).
   Process states in order (breadth-first). For each symbol after a dot, in the order those symbols
   first appear, compute GOTO. A kernel never seen before becomes a new state with the next number.
   The result is 83 states, numbered the same way on every run.
6. **Table** (`slr_table.build_tables`), for every state I:
   - item `A → α . a β` with terminal a: ACTION[I, a] = shift to GOTO(I, a);
   - complete item `A → α .`: ACTION[I, b] = reduce by that production, for every b in FOLLOW(A);
   - `S' → program .`: ACTION[I, $] = accept;
   - non-terminal B after a dot: GOTO[I, B] = GOTO(I, B).
   If a cell gets two different entries, that is a conflict. The generator stops with an error if
   there is any conflict or the number of states is not 83. Our grammar has 0 conflicts.
7. **Driver** (`sift/parser.py`): a stack of states and a matching stack of tree nodes. It loops on
   ACTION[top state, current terminal]: shift (push leaf and state, read on), reduce (pop |rhs|,
   build a node, push GOTO), accept, or error (stop and report).

## Computing FIRST and FOLLOW by hand

**FIRST(X)** is the set of terminals that can start a string derived from X (plus ε if X can derive
the empty string).

- For a terminal a: FIRST(a) = {a}.
- For `A → Y1 Y2 … Yk`: add FIRST(Y1) without ε; if Y1 can be empty, add FIRST(Y2) without ε, and
  so on; if all of them can be empty (or k = 0), add ε.
- Repeat over all productions until no set changes.

Example: `stmts → ε` puts ε in FIRST(stmts). `stmts → stmts stmt` then adds FIRST(stmt)
= { LOAD, LET, KEEP, SORT, SHOW, PLOT, IF, ID }, because stmts can be empty.

**FOLLOW(A)** is the set of terminals that can come right after A in some sentential form.

- Put `$` in FOLLOW(S').
- For `B → α A β`: add FIRST(β) without ε to FOLLOW(A).
- If β is empty or can derive ε: add FOLLOW(B) to FOLLOW(A).
- Repeat until no set changes.

Example: FOLLOW(expr) = FOLLOW(stmt) (expr ends productions 5, 6, 9) ∪ FOLLOW(cond) (expr ends
production 22) ∪ {RELOP} (production 22) ∪ {+, -} (23, 24) ∪ {)} (34). FOLLOW(cond) adds THEN.

## Why SLR uses FOLLOW

An LR(0) state with a complete item `A → α .` does not say when to reduce. LR(0) would reduce on
every input, which causes shift/reduce conflicts. SLR(1) reduces only when the next terminal can
actually follow A in some sentence, which is FOLLOW(A). Example: I21 contains
`expr → term .` and `term → term . * factor`. `*` is not in FOLLOW(expr), so on `*` we shift (s39),
and on `+` (which is in FOLLOW(expr)) we reduce by 25. This is what gives `*` higher precedence
than `+`.

## How the error message is built

When ACTION[state, terminal] is empty:

1. The **expected set** is every terminal that could really come next. The parser remembers the
   state stack from when the bad token was first looked at (before any reduces that token caused).
   For each terminal, `can_shift` copies that stack and follows the table: reduce, reduce, …
   until it reaches a shift or accept (keep the terminal) or an empty cell (drop it). The kept
   terminals are listed in table column order.
2. Each terminal is named for the user:
   - keywords in lowercase (`where`, `then`);
   - symbols as typed (`(`, `)`, `+`);
   - ID → "a name", NUMLIT → "a number", STRLIT → "a text", RELOP → "a comparison";
   - `$` → "the end of the program".
3. The names are joined as "a, b or c".
4. **Found** is the token as the user typed it (`Score`, not `score`), or "the end of the program"
   at EOF.
5. **Line** is where the missing token belongs: the line of the token before the bad one. A `)`
   missing at the end of line 4 is reported on line 4, even though the parser only notices at
   `show` on line 5.

Results:
- `Line 4: I expected where, but found score.`
- `Line 2: I expected then, +, -, * or /, but found show.`

**Why not just list the error state's ACTION row?** SLR reduces on all of FOLLOW(A). With
`if 1 > 2` followed by `show`, the parser first reduces `2` up to `cond` (SHOW is in FOLLOW(cond))
and only then hits the error in the state after `IF cond`, where THEN is the only entry. That would
say only "I expected then", although `+ - * /` were also possible after `2`. The opposite also
happens: the row of `factor → NUMLIT .` has `r29` on `)`, `then` and RELOP, which can't follow
`show 1`. Replaying from the earlier stack gives the exact list.

## Ten viva questions

1. **Why is this SLR(1) and not LR(0)?**
   Several states mix a complete item with shift items (for example I21:
   `expr → term .` and `term → term . * factor`). LR(0) would have conflicts there. Using FOLLOW
   for reduces removes all conflicts: 0 in 83 states.

2. **Where do the 83 states come from? Did you write the table by hand?**
   Our own generator, `sift/slr_table.py`, builds the canonical LR(0) collection with closure and
   goto, then fills ACTION/GOTO. No parser tool is used. The output is saved in
   `sift/slr_table_data.py`, and a test checks that it equals a fresh build.

3. **Why does the expression automaton have 18 states and not 12?**
   12 is the textbook E/T/F grammar. Sift adds `-` and `/` (4 more states: after the operator, and
   the complete item) and NUMLIT and STRLIT next to ID (2 more states).

4. **How does the parser handle `stmts → ε`?**
   The item `stmts → .` is complete in I3, I44 and I67. The parser reduces by 3 on every terminal in
   FOLLOW(stmts). It pops nothing, pushes a `stmts` node with an ε child, and goes to
   GOTO[state, stmts].

5. **How does the parser tell `score` from `mean(students.score)`?**
   In I25 the item `factor → ID .` is reduced on FOLLOW(factor), and `(` shifts to I41 for the
   function-call productions 32 and 33. `(` is not in FOLLOW(factor), so there is no conflict.

6. **How does it decide between `if … done` and `if … otherwise … done`?**
   In I57, after `IF cond THEN stmts`, DONE shifts to I66 (production 11) and OTHERWISE shifts to
   I67 (production 12). The choice is made by the next token.

7. **Why is `1 + 2 * 3` parsed as `1 + (2 * 3)`?**
   After `expr + term` (I50), `*` shifts (s39) instead of reducing by 23, because `*` is not in
   FOLLOW(expr). So `2 * 3` is reduced first (production 26), and then `expr + term` (production 23).

8. **Why is `1 - 2 - 3` left-associative?**
   The grammar is left-recursive (`expr → expr - term`). In I51 (`expr → expr - term .`), `-` is in
   FOLLOW(expr), so the parser reduces `1 - 2` before shifting the second `-`.

9. **What happens after a syntax error? Does the parser recover?**
   No. It stops at the first error, as the brief asks, and reports one message. If the scanner found
   lexical errors, the parser does not run at all.

10. **What do the trace columns mean?**
    - Step: the step number.
    - Stack: states and grammar symbols interleaved, starting at state 0.
    - Input: the remaining terminals (cut with `…`, always ending in `$`).
    - Action: shift N, reduce n with the production, accept, or error.

    The sample program takes 175 steps.
