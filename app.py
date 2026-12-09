"""Sift compiler window (Streamlit).

Run with:  streamlit run app.py
"""

from pathlib import Path

import streamlit as st

ROOT = Path(__file__).parent
SAMPLE = (ROOT / "examples" / "sample.sift").read_text(encoding="utf-8")

st.set_page_config(page_title="Sift compiler", layout="wide")
st.title("Sift compiler")

source = st.text_area("Sift program", value=SAMPLE, height=380)
csv_file = st.file_uploader("CSV data file", type=["csv"])
run = st.button("Run", type="primary")

# TODO(phase 1-3): on Run, call lexer.scan -> parser.parse -> checker.check ->
#   codegen.generate -> exec, stopping at the first phase that reports errors.

tokens_tab, parse_tab, problems_tab, code_tab = st.tabs(
    ["Tokens", "Parse", "Problems", "Python code"]
)
for tab in (tokens_tab, parse_tab, problems_tab, code_tab):
    with tab:
        st.info("Not implemented yet")
