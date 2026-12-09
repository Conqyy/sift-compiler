# Phase 1 Report — Scanner

_Draft for the team to edit. Fill in the team table, the screenshots and the AI declaration before
submitting._

| Name | Student ID |
|---|---|
| _Member 1_ | _ID_ |
| _Member 2_ | _ID_ |
| _Member 3_ | _ID_ |
| _Member 4_ | _ID_ |

## 1. What the scanner does

`sift/lexer.py` reads a Sift program and produces:

1. the **total number of tokens**,
2. the **token list** in the form `<TYPE, line, lexeme>`, e.g. `<KEYWORD, 3, load>`,
3. a **symbol table** of each identifier and the line where it first appears,
4. every **lexical error** with its line number.

It runs from the command line (`python -m sift.lexer examples/sample.sift`) and from the window
(`streamlit run app.py`, then **Run**). The window shows the count, the token table and the symbol
table in the **Tokens** tab, and the errors in the **Problems** tab.

The scanner is written by hand in Python. It uses only the standard `re` module, with one regular
expression per token class; no Lex, Flex, ANTLR or PLY.

## 2. Design

### 2.1 Longest match over one RE per class

The scanner keeps a position `pos` and a line counter. At each position it tries every token class's
regular expression with `pattern.match(source, pos)` and keeps the **longest** match. A tie goes to the
class listed first. The order is:

| # | Class | Regular expression | Produces |
|---|---|---|---|
| 1 | WHITESPACE | `[ \t\r\n]+` | nothing (line breaks counted) |
| 2 | COMMENT | `#[^\n]*` | nothing |
| 3 | TEXT | `"[^"\r\n]*"` | TEXT token |
| 4 | UNCLOSED_TEXT | `"[^"\r\n]*` | error: text with no closing quote |
| 5 | NUMBER | `[0-9]{1,10}(\.[0-9]+)?` | NUMBER token |
| 6 | BAD_NUMBER | `[0-9][A-Za-z0-9_.]*` | error: malformed number |
| 7 | IDENTIFIER | `[A-Za-z][A-Za-z0-9_]*` | KEYWORD or IDENTIFIER token |
| 8 | OPERATOR | `==\|!=\|<=\|>=\|[=+\-*/<>]` | OPERATOR token |
| 9 | DELIMITER | `[(),.]` | DELIMITER token |

If no class matches, the character is an **unknown symbol**: the scanner reports it and moves one
character on. The scanner never stops at an error, so one run reports every lexical error in the
program.

### 2.2 How longest match finds the errors

Two of the classes describe malformed input, so the same longest-match rule finds them:

- **Text with no closing quote.** For `"abc"`, TEXT matches 5 characters and UNCLOSED_TEXT only 4,
  so TEXT wins. For `"abc` at the end of a line, only UNCLOSED_TEXT matches. Text cannot cross a line
  break, so the error is reported on the line where the text starts.
- **Malformed number.** For `78.4`, NUMBER and BAD_NUMBER both match 4 characters, so NUMBER wins
  the tie. For `3.4.5` (two points), `12abc` (letters), `7.` (no digits after the point) and
  `12345678901` (11 digits), BAD_NUMBER matches more characters than NUMBER can, so it wins and an
  error is reported. The message says which rule the number broke.
- **Name longer than 16 characters.** After an IDENTIFIER match, the scanner checks the length.
  A name of more than 16 characters is reported and produces no token.
- **Two-character operators.** `>=`, `<=`, `==` and `!=` come first in the OPERATOR expression, so
  `>=` is one token, not `>` followed by `=`. A `!` on its own is an unknown symbol.

### 2.3 Keywords, case and the symbol table

An IDENTIFIER match is converted to lowercase and then looked up in the table of 22 reserved words.
If it is reserved, a KEYWORD token is produced (so `LOAD`, `Load` and `load` are the same keyword).
Otherwise an IDENTIFIER token is produced, and the name goes into the symbol table with its line
number if it is not there yet. Function names like `count` and `mean` are ordinary identifiers, so
they appear in the symbol table too. Text literals keep their quotes and original case.

### 2.4 Tokens for the parser

Each token stores its grammar terminal (`LOAD`, `ID`, `NUMLIT`, `RELOP`, …), its lexeme and its line.
The display type (`KEYWORD`, `IDENTIFIER`, `NUMBER`, `TEXT`, `OPERATOR`, `DELIMITER`) is derived
from the terminal. The scanner also adds one end-of-input token `$` for the Phase 2 parser. That token
is not counted or shown in the Phase 1 output.

## 3. DFA for identifiers and numbers

```mermaid
flowchart LR
    start(( )) --> q0((q0))
    q0 -- "letter" --> q1(((q1<br/>IDENTIFIER)))
    q1 -- "letter, digit, _" --> q1
    q0 -- "digit" --> q2(((q2<br/>NUMBER)))
    q2 -- "digit" --> q2
    q2 -- "." --> q3((q3))
    q3 -- "digit" --> q4(((q4<br/>NUMBER)))
    q4 -- "digit" --> q4
    q2 -- "letter, _" --> e((error<br/>malformed number))
    q3 -- "letter, _, ., other" --> e
    q4 -- "letter, _, ." --> e
```

- q1, q2 and q4 are accepting states (double circles). q3 is not accepting: a number cannot end with
  a point.
- In q1, the scanner checks the length when the identifier ends. More than 16 characters is an error;
  otherwise it looks the name up in the keyword table.
- In q2, more than 10 digits is a malformed number.
- From q2 and q4, any other character (space, operator, delimiter) ends the number and accepts it.

## 4. Test programs and results

The five programs are in `tests/phase1/programs/`. `tests/phase1/test_lexer.py` checks each
program's token count, symbol table and errors automatically (`pytest`). The token counts were also
checked by hand, line by line.

| # | Program | What it tests | Tokens | Errors |
|---|---|---|---|---|
| 1 | `correct_1_sample.sift` | the course sample program | 83 | none |
| 2 | `correct_2_operators.sift` | all operators and delimiters, decimals, comments, blank lines, `if` without `otherwise`, `plot line` | 106 | none |
| 3 | `correct_3_case.sift` | upper/mixed-case keywords and names, 16-character names, a 10-digit number, `_` in names | 64 | none |
| 4 | `error_1_symbols_text.sift` | unknown symbols and an unclosed text | 35 | 4 |
| 5 | `error_2_numbers_names.sift` | malformed numbers and a 17-character name | 39 | 5 |

### Test 1 — sample program (correct)
Total tokens: **83**. Symbol table: grades 2, students 3, name 3, score 3, hours 3, total 4, count 4,
passed 6, avg 7, mean 7. No lexical errors.

_Screenshot: `screenshots/test1.png`_

### Test 2 — operators (correct)
Total tokens: **106**. Symbol table: prices 2, items 3, title 3, price 3, qty 3, total 6, sum 6,
share 7, count 7. No lexical errors. The comments on lines 1 and 5, the trailing comment on line 25
and the blank lines produce no tokens, and the line numbers stay correct after them.

_Screenshot: `screenshots/test2.png`_

### Test 3 — case-insensitivity (correct)
Total tokens: **64**. `ANALYSIS`, `Load`, `TEXT`, `DESC`, `END` and so on are all scanned as keywords
in lowercase. `Readings`, `READINGS` and `readings` are one identifier, `readings`, first seen on
line 3. `hottest_city_tmp` and `rain_total_mm_26` are exactly 16 characters and are accepted.
`1234567890` (10 digits) is a valid number. No lexical errors.

_Screenshot: `screenshots/test3.png`_

### Test 4 — unknown symbols and unclosed text (errors)
```
Line 4: unknown symbol '$'
Line 5: text has no closing quote: "summer sale
Line 6: unknown symbol '!'
Line 7: unknown symbol '@'
```
35 tokens are still produced. For example, `2` after the `$` on line 4 and `100` after the `!` on
line 6 are scanned.

_Screenshot: `screenshots/test4.png`_

### Test 5 — malformed numbers and a long name (errors)
```
Line 4: malformed number '3.4.5': a number can have only one decimal point
Line 5: malformed number '12abc': a number cannot contain letters
Line 6: malformed number '12345678901': a number can have at most 10 digits before the decimal point
Line 7: name 'monthly_cost_avg1' is longer than 16 characters (17)
Line 8: malformed number '7.': a decimal point must be followed by digits
```
39 tokens are still produced.

_Screenshot: `screenshots/test5.png`_

### Other automated checks
`tests/phase1/test_lexer.py` also covers single cases: the 22 keywords in any case, the 16/17-character
name limit, the 10/11-digit number limit, `students.score` as identifier–dot–identifier, `>=` against
`>` `=`, operators without spaces (`a>=60`), `#` inside text, line numbers across blank lines and
comments, and the window (Run shows 83 tokens and no problems; an error program shows 5 problems).
All tests pass.

## 5. How to reproduce

```
pip install -r requirements.txt
python -m sift.lexer tests/phase1/programs/correct_1_sample.sift
streamlit run app.py
pytest
```

## 6. AI tools declaration

_Placeholder: the team must complete this section. It should list each tool and what it produced. For
example: Claude (Anthropic) drafted `sift/lexer.py`, the token categories in `sift/tokens.py`, the
Tokens/Problems tabs in `app.py`, the test programs and `tests/phase1/test_lexer.py`, and the first
drafts of this report and `language_spec.md`. Also say what the team reviewed, changed or wrote
itself._
