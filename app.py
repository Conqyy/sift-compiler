"""Sift compiler window (Streamlit).

Run with:  streamlit run app.py
"""

from pathlib import Path

import pandas as pd
import streamlit as st

from sift.lexer import scan, visible_tokens
from sift.parser import parse, tree_text

ROOT = Path(__file__).parent
SAMPLE = (ROOT / "examples" / "sample.sift").read_text(encoding="utf-8")

st.set_page_config(page_title="Sift compiler", layout="wide")
st.title("Sift compiler")

source = st.text_area("Sift program", value=SAMPLE, height=380)
csv_file = st.file_uploader("CSV data file", type=["csv"])  # used from Phase 3

if st.button("Run", type="primary"):
    # Scanner -> parser, stopping at the first phase that reports errors.
    # TODO(phase 3): checker.check -> codegen.generate -> exec.
    scanned = scan(source)
    st.session_state["scan"] = scanned
    st.session_state["parse"] = None if scanned[2] else parse(scanned[0])

result = st.session_state.get("scan")
parsed = st.session_state.get("parse")

tokens_tab, parse_tab, problems_tab, code_tab = st.tabs(
    ["Tokens", "Parse", "Problems", "Python code"]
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
    if result is None:
        st.info("Press Run to scan the program")
    else:
        errors = result[2]
        if errors:
            for err in errors:
                st.error(str(err))
        else:
            st.success("No lexical errors")
            if parsed is None:
                st.info("Press Run to parse the program")
            elif parsed[2]:
                st.error(parsed[2])
            else:
                st.success("No syntax errors")

with code_tab:
    st.info("Not implemented yet")
