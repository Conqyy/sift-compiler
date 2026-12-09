"""Sift: a small language for data scientists, compiled to pandas + matplotlib.

Pipeline: scanner (lexer) -> SLR(1) parser -> type/scope checker -> codegen -> exec.
A run stops at the first phase that reports errors.
"""

__version__ = "0.1.0"
