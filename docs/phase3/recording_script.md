# Screen recording script (target 2:30, within 2–3 minutes)

The recording shows the window running the brief's sample program.

## Before you record

- Run `streamlit run app.py` and open the window in a browser at a width where the whole code box fits.
- Clear the code box (select all, delete). Have `examples/sample.sift` open in an editor so you can paste it.
- Have `data/students.csv` ready to drag in, or know where it is for the file picker.
- Close other tabs and notifications. Zoom the browser to 100–110 % so the text can be read in the video.

## Steps

| # | Time (start–end) | What to do on screen | What to say |
|---|---|---|---|
| 1 | 0:00–0:12 | Show the empty window: the title, the code box, the CSV uploader, the Run button and the five tabs. | "This is our Sift compiler. You type a Sift program here, upload a CSV file, and press Run. The tabs show each phase of the compiler." |
| 2 | 0:12–0:30 | Paste the sample program into the code box. Scroll it slowly from `analysis Grades` to `end`. | "This is the sample program from the brief. It loads students.csv, keeps the students with 60 or more, works out the count and the average, prints them, sorts the table and draws a bar chart." |
| 3 | 0:30–0:40 | Upload `students.csv` with the uploader and wait until its name appears under it. | "Now I upload students.csv. A CSV with the same name as the file in load is used; otherwise the compiler looks in the data folder." |
| 4 | 0:40–1:00 | Press **Run**. Scroll through the Result area: the three printed lines, the table, then the bar chart. | "Run goes scanner, parser, checker, Python, then runs the code. We get 'Passed: 5 of 8', an average of 78.4, and 'Room to improve.' Then come the five passing students from Huda with 91 down to Khalid with 66, and a bar chart of their scores." |
| 5 | 1:00–1:15 | Open the **Tokens** tab. Point at "Total tokens 83", the token list and the symbol table. | "The Tokens tab is Phase 1: 83 tokens, each with its type, line and lexeme, and the identifiers with the line where each first appears." |
| 6 | 1:15–1:35 | Open the **Parse** tab. Scroll the trace a little, then show "Parsing successful" and the top of the parse tree. | "The Parse tab is Phase 2: our own SLR(1) driver. Every step shows the stack, the input and the action, 175 steps in all, ending in accept, and then the parse tree." |
| 7 | 1:35–1:50 | Open the **Symbols** tab. | "The Symbols tab is the Phase 3 symbol table. Each entry has its name, kind, type, scope and line. Students is a table in the global scope, its three columns are in the students column scope, and total, passed and avg are global number variables." |
| 8 | 1:50–2:08 | Open the **Python code** tab. Point at `pd.read_csv`, `len(students)`, the `str(...)` joins and the if/else. | "This is the Python our generator writes: pandas for the data and matplotlib for the chart. load becomes read_csv, count becomes len, and when plus joins text, each side is wrapped in str. It is exactly the code in the brief." |
| 9 | 2:08–2:22 | Open the **Problems** tab: four green lines. | "The Problems tab shows each phase: no lexical errors, no syntax errors, no type or scope errors, and the program ran without errors." |
| 10 | 2:22–2:35 | In the code box, change line 7 to `let avg = mean(students.name)` and press **Run**. Open **Problems**. | "If I take the mean of a text column, the checker stops the run: 'Line 7: mean needs a number column, but name is text.' Nothing after the checker runs." |

The total is about 2:35. If you run long, shorten step 6 (show only the end of the trace) or skip step 10.

## After recording

- Undo the change from step 10 if you save the program.
- Check that the video shows the printed values, the table, the chart and every tab clearly.
