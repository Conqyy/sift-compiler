"""Sift compiler window (Streamlit).

Run with:  streamlit run app.py

Run goes scanner -> parser -> checker -> Python -> run and stops at the first
phase that finds errors (``sift.pipeline``). The generated code calls
``show`` and ``plot`` (``sift.runtime``); this window draws what they
collected: printed values, tables (st.dataframe) and charts (st.pyplot).
"""

from pathlib import Path

import pandas as pd
import streamlit as st

from sift.lexer import visible_tokens
from sift.parser import tree_text
from sift.pipeline import PHASES, compile_and_run

ROOT = Path(__file__).parent
SAMPLE = (ROOT / "examples" / "sample.sift").read_text(encoding="utf-8")

st.set_page_config(page_title="Sift compiler", layout="wide")
st.title("Sift compiler")

source = st.text_area("Sift program", value=SAMPLE, height=380)
csv_files = st.file_uploader(
    "CSV data files",
    type=["csv"],
    accept_multiple_files=True,
    help="A file is used when its name matches the file in load; otherwise the file is read from data/.",
)

if st.button("Run", type="primary"):
    uploads = {f.name: f.getvalue() for f in csv_files or []}
    st.session_state["outcome"] = compile_and_run(source, uploads)

outcome = st.session_state.get("outcome")
result = None if outcome is None else (outcome.tokens, outcome.lex_symbols, outcome.lex_errors)
parsed = None if outcome is None else outcome.parsed
stopped = None if outcome is None or outcome.failed is None else PHASES[outcome.failed]

# --- Result area -------------------------------------------------------------------

st.subheader("Result")
if outcome is None:
    st.info("Press Run to run the program")
elif outcome.run is None:
    st.info(f"Nothing ran: the run stopped at {stopped}. See the Problems tab.")
else:
    texts: list[str] = []

    def flush_texts() -> None:
        if texts:
            st.code("\n".join(texts), language=None)
            texts.clear()

    for out in outcome.run.outputs:
        if out.kind == "text":
            texts.append(out.value)
            continue
        flush_texts()
        if out.kind == "table":
            shown = len(out.value)
            st.caption(f"Table: {out.rows} rows" + (f", first {shown} shown" if shown < out.rows else ""))
            st.dataframe(out.value, hide_index=True)
        else:
            st.pyplot(out.value, width="content")
    flush_texts()
    if outcome.run.error:
        st.info("The run stopped with an error. See the Problems tab.")
    elif not outcome.run.outputs:
        st.info("The program ran but showed nothing")

tokens_tab, parse_tab, problems_tab, code_tab, symbols_tab = st.tabs(
    ["Tokens", "Parse", "Problems", "Python code", "Symbols"]
)

with tokens_tab:
    if result is None:
        st.info("Press Run to scan the program")
    else:
        tokens, symbols, errors = result
        shown = visible_tokens(tokens)
        st.metric("Total tokens", len(shown))
        st.dataframe(
            pd.DataFrame(
                {
                    "#": range(1, len(shown) + 1),
                    "Type": [t.type.category for t in shown],
                    "Line": [t.line for t in shown],
                    "Lexeme": [t.lexeme for t in shown],
                }
            ),
            hide_index=True,
            width="stretch",
        )
        st.subheader("Symbol table")
        st.dataframe(
            pd.DataFrame(
                {"Identifier": list(symbols), "First line": list(symbols.values())}
            ),
            hide_index=True,
        )
        with st.expander("Token list as text"):
            st.code("\n".join(str(t) for t in shown), language=None)

with parse_tab:
    if result is None:
        st.info("Press Run to parse the program")
    elif parsed is None:
        st.info("The parser did not run because the scanner found errors (see Problems)")
    else:
        tree, trace, syntax_error = parsed
        st.dataframe(
            pd.DataFrame(
                {
                    "Step": [r.step for r in trace],
                    "Stack": [r.stack for r in trace],
                    "Input": [r.input for r in trace],
                    "Action": [r.action for r in trace],
                }
            ),
            hide_index=True,
            width="stretch",
            height=300,
            column_config={
                "Step": st.column_config.NumberColumn(width=45),
                "Stack": st.column_config.TextColumn(width=330),
                "Input": st.column_config.TextColumn(width=280),
                "Action": st.column_config.TextColumn(width=270),
            },
        )
        if syntax_error:
            st.error(syntax_error)
        else:
            st.success("Parsing successful")
            st.subheader("Parse tree")
            st.code(tree_text(tree), language=None)

with problems_tab:
    if outcome is None:
        st.info("Press Run to scan the program")
    else:
        if stopped:
            st.warning(f"Stopped at {stopped}. The phases after it did not run.")
        errors = outcome.lex_errors
        if errors:
            for err in errors:
                st.error(str(err))
        else:
            st.success("No lexical errors")
            if outcome.syntax_error:
                st.error(outcome.syntax_error)
            else:
                st.success("No syntax errors")
                if not outcome.check.ok:
                    for message in outcome.check.messages:
                        st.error(message)
                else:
                    st.success("No type or scope errors")
                    if outcome.run.error:
                        st.error(outcome.run.error)
                    else:
                        st.success("The program ran without errors")

with code_tab:
    if outcome is None:
        st.info("Press Run to make the Python code")
    elif outcome.python is None:
        st.info(f"No Python code: the run stopped at {stopped} (see Problems)")
    else:
        st.code(outcome.python, language="python", wrap_lines=True)

with symbols_tab:
    if outcome is None or outcome.check is None:
        st.info("Press Run to check the program" if outcome is None else
                f"The checker did not run: the run stopped at {stopped} (see Problems)")
    else:
        rows = outcome.check.table.rows()
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch",
                     height=35 * (len(rows) + 1) + 3)        # tall enough for every entry
        st.caption(
            "Lookup: a table or variable is looked up in the innermost open block first, "
            "then global. In keep t where …, t's columns come first, then the variables. "
            "sort, plot and t.c look in t's columns only."
        )
