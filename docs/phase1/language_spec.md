# Sift — Language Specification

_Draft for the team to edit. Course: Compiler Construction, Phase 1._

## 1. Overview

Sift is a small language for data analysts with little coding experience. A program loads a CSV
file with declared column types, filters and sorts it, computes counts and averages, prints results,
branches on a condition and draws a bar or line chart, in about ten readable lines. Sift programs are
compiled to Python that uses pandas (data) and matplotlib (charts).

A program is one `analysis` block. Each statement goes on its own line, `if` blocks close with
`done`, and the whole program closes with `end`. The language is **case-insensitive**: keywords and
names can be written in any case and are stored in lowercase.

## 2. Statements

| Statement | Syntax | Meaning |
|---|---|---|
| Load | `load t from "file.csv" with (col type, …)` | Read a CSV file into table `t`; the list gives each column's type |
| Let | `let x = expr` | Make a variable; its type comes from the value |
| Assign | `x = expr` | Change a variable (same type only) |
| Keep | `keep t where condition` | Keep only the rows that match |
| Sort | `sort t by col asc` / `desc` | Sort the table |
| Show | `show expr` | Print a value, or the first 10 rows of a table |
| Plot | `plot bar` / `line t y-col by x-col` | Draw a chart |
| If | `if condition then … [otherwise …] done` | Choose what to run (`otherwise` is optional) |

## 3. Types

| Type | Written as | Comes from |
|---|---|---|
| number | `number` | number literals, arithmetic, `count`, `mean`, `sum`, `min`, `max` |
| text | `text` | text literals; `+` with a text operand joins text |
| table | — | `load` |
| column | — | the `with (…)` list of a `load` |

Built-in functions: `mean`, `sum`, `min` and `max` take a number column (`mean(students.score)`), and
`count` takes a table (`count(students)`). They are ordinary identifiers to the scanner.

## 4. Reserved words (22)

`analysis end load from with let keep where sort by asc desc show plot bar line if then otherwise
done number text`

## 5. Operators and delimiters

| Kind | Symbols | Meaning |
|---|---|---|
| Assignment | `=` | `let x = …`, `x = …` |
| Arithmetic | `+ - * /` | `*` and `/` bind tighter than `+` and `-`; all are left-associative |
| Comparison | `== != < > <= >=` | exactly one comparison per condition |
| Delimiters | `( ) , .` | grouping and calls, column-list separator, `table.column` |

## 6. Token classes and regular expressions

The scanner uses one regular expression per token class. At each position it takes the **longest
match**, and a tie goes to the class listed first.

| Token class | Rule | Regular expression |
|---|---|---|
| Identifier | A letter, then letters, digits or `_`; at most 16 characters; stored in lowercase | `[A-Za-z][A-Za-z0-9_]*` |
| Keyword | An identifier that is one of the 22 reserved words (checked after matching an identifier) | same as identifier |
| Number | 1–10 digits with an optional decimal part (`60`, `78.4`) | `[0-9]{1,10}(\.[0-9]+)?` |
| Text | Characters in double quotes on one line (`"students.csv"`) | `"[^"\r\n]*"` |
| Operator | `= + - * / == != < > <= >=` | `==\|!=\|<=\|>=\|[=+\-*/<>]` |
| Delimiter | `( ) , .` | `[(),.]` |
| Comment | `#` to the end of the line, skipped | `#[^\n]*` |
| White space | spaces, tabs and line breaks, skipped | `[ \t\r\n]+` |

Lexical errors (each reported with its line number; scanning continues afterwards):

| Error | Example | Detected by |
|---|---|---|
| Unknown symbol | `$`, `@`, a lone `!` | no class matches |
| Text with no closing quote | `"summer sale` | `"[^"\r\n]*` is the longest match |
| Malformed number | `3.4.5`, `12abc`, `7.`, `12345678901` | `[0-9][A-Za-z0-9_.]*` is longer than any valid number |
| Name longer than 16 characters | `monthly_cost_avg1` | length check after an identifier match |

## 7. Sample programs

**Program 1: the course sample**
```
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

**Program 2: every operator, decimals and a line chart**
```
analysis Prices
  load items from "items.csv" with (title text, price number, qty number)
  let total = sum(items.price) * 1.15 - 2.5
  let share = (total + 10) / count(items)
  keep items where price <= 99.99
  if share < 50 then
    show "Cheap: " + share
  done
  sort items by price asc
  plot line items price by title
end
```

**Program 3: case-insensitive keywords and names**
```
ANALYSIS Weather_2026
  Load Readings From "weather.csv" With (City TEXT, Temp_C NUMBER, Rain_mm Number)
  LET hottest_city_tmp = MAX(readings.temp_c)
  Keep readings Where Temp_C > 30.5
  SHOW "Hot days: " + COUNT(Readings)
  Sort READINGS By Temp_C DESC
  Plot Bar readings rain_mm BY city
END
```
