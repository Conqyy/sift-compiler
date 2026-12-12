"""Phase 3: run the generated Python, with the helpers it calls.

The generated code uses three names: ``pd``, ``show`` and ``plot``.
``execute`` runs it with ``exec`` in a fresh namespace that holds exactly
those three, and collects what it shows:

* ``show(value)`` records text, or the first 10 rows of a table;
* ``plot(kind, table, y, x)`` draws a matplotlib bar or line chart.

The window (``app.py``) then draws the collected outputs with Streamlit
(``st.text``, ``st.dataframe``, ``st.pyplot``). Keeping the helpers here,
apart from Streamlit, lets the tests run programs without a window.

``pd`` is pandas, except that ``pd.read_csv`` first finds the file: a CSV
uploaded in the window with the same file name, otherwise the file in
``data/``. It also turns pandas' errors into plain messages
("students.csv has no column called hours.") and checks the columns hold
the types declared in the ``with (...)`` list.
"""

from __future__ import annotations

import io
import traceback
import warnings
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pandas as pd
from matplotlib.figure import Figure

DATA_DIR = Path(__file__).resolve().parents[1] / "data"
SHOW_ROWS = 10
FILENAME = "<sift>"


class SiftRunError(Exception):
    """A run-time problem with a plain message for the analyst."""


@dataclass
class Output:
    kind: str                  # "text" | "table" | "chart"
    value: Any                 # str, DataFrame (first 10 rows) or matplotlib Figure
    rows: int = 0              # tables: rows in the whole table
    info: dict = field(default_factory=dict)   # charts: kind, y, x, points


@dataclass
class RunResult:
    outputs: list[Output] = field(default_factory=list)
    error: str | None = None   # "Line 3: students.csv has no column called hours."

    @property
    def texts(self) -> list[str]:
        return [o.value for o in self.outputs if o.kind == "text"]


class Pandas:
    """Stands in for ``pd`` in the generated code: pandas itself, with a
    ``read_csv`` that finds uploaded files and explains its errors."""

    def __init__(self, uploads: dict[str, bytes], data_dir: Path,
                 declared: dict[str, dict[str, str]]) -> None:
        self._uploads = uploads
        self._data_dir = data_dir
        self._declared = declared      # file name -> {column: number/text}

    def __getattr__(self, name: str) -> Any:
        return getattr(pd, name)

    def _source(self, file: str) -> Any:
        base = Path(file).name
        for name, data in self._uploads.items():          # an uploaded file with the same name
            if name == base:
                return io.BytesIO(data)
        for name, data in self._uploads.items():          # ... ignoring upper/lower case
            if name.lower() == base.lower():
                return io.BytesIO(data)
        path = self._data_dir / file                      # otherwise data/
        if not path.is_file():
            raise SiftRunError(f"{file} was not found. Upload it, or put it in the data folder.")
        return path

    def read_csv(self, file: str, usecols: list[str], **kwargs: Any) -> pd.DataFrame:
        source = self._source(file)
        try:
            table = pd.read_csv(source, usecols=usecols, **kwargs)
        except ValueError:
            # pandas: "Usecols do not match columns, columns expected but not found: [...]"
            if hasattr(source, "seek"):
                source.seek(0)
            header = list(pd.read_csv(source, nrows=0).columns)
            missing = [c for c in usecols if c not in header]
            if not missing:
                raise
            raise SiftRunError(f"{file} has no column called {missing[0]}.") from None
        except pd.errors.EmptyDataError:
            raise SiftRunError(f"{file} is empty.") from None
        return self._apply_types(file, table)

    def _apply_types(self, file: str, table: pd.DataFrame) -> pd.DataFrame:
        """Make each column the type the with (...) list declared."""
        for column, type_ in self._declared.get(file, {}).items():
            if column not in table:
                continue
            values = table[column]
            if type_ == "number" and not pd.api.types.is_numeric_dtype(values):
                numbers = pd.to_numeric(values, errors="coerce")
                bad = values[numbers.isna() & values.notna()]
                if len(bad):
                    raise SiftRunError(f"{file}: {column} should hold numbers, "
                                       f"but it has {bad.iloc[0]!r}.")
                table[column] = numbers
            elif type_ == "text" and pd.api.types.is_numeric_dtype(values):
                table[column] = values.astype(str)
        return table


def make_show(outputs: list[Output]):
    def show(value: Any) -> None:
        """Print text, or the first 10 rows of a table."""
        if isinstance(value, pd.DataFrame):
            outputs.append(Output("table", value.head(SHOW_ROWS).reset_index(drop=True), len(value)))
        else:
            outputs.append(Output("text", str(value)))
    return show


def make_plot(outputs: list[Output]):
    def plot(kind: str, table: pd.DataFrame, y: str, x: str) -> None:
        """Draw a bar or line chart of column y by column x."""
        fig = Figure(figsize=(7, 3.6), dpi=100)
        ax = fig.add_subplot()
        xs = table[x] if pd.api.types.is_numeric_dtype(table[x]) else table[x].astype(str)
        if kind == "bar":
            ax.bar(xs.astype(str), table[y], color="#4C72B0")
        else:
            ax.plot(xs, table[y], marker="o", color="#4C72B0")
        ax.set_xlabel(x)
        ax.set_ylabel(y)
        ax.set_title(f"{y} by {x}")
        ax.grid(axis="y", alpha=0.3)
        if len(table) > 6 and not pd.api.types.is_numeric_dtype(table[x]):
            ax.tick_params(axis="x", labelrotation=45)
        fig.tight_layout()
        outputs.append(Output("chart", fig, len(table),
                              {"kind": kind, "y": y, "x": x, "points": len(table)}))
    return plot


def sift_line(error: BaseException, line_map: list[int]) -> int | None:
    """The Sift line of the generated-code line where ``error`` happened."""
    for frame in reversed(traceback.extract_tb(error.__traceback__)):
        if frame.filename == FILENAME and frame.lineno and frame.lineno <= len(line_map):
            return line_map[frame.lineno - 1]
    return None


def execute(code: str, line_map: list[int] | None = None,
            uploads: dict[str, bytes] | None = None, data_dir: Path = DATA_DIR,
            declared: dict[str, dict[str, str]] | None = None) -> RunResult:
    """Run generated code with ``exec``; collect its outputs or its first error.

    ``line_map[i]`` is the Sift line of Python line ``i + 1``;
    ``declared`` maps each loaded file to its declared column types.
    """
    result = RunResult()
    namespace = {
        "pd": Pandas(uploads or {}, data_dir, declared or {}),
        "show": make_show(result.outputs),
        "plot": make_plot(result.outputs),
    }
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            exec(compile(code, FILENAME, "exec"), namespace)
    except Exception as error:  # noqa: BLE001 - every run-time problem becomes a message
        line = sift_line(error, line_map or [])
        prefix = f"Line {line}: " if line else ""
        if isinstance(error, SiftRunError):
            result.error = prefix + str(error)
        elif isinstance(error, ZeroDivisionError):
            result.error = prefix + "division by zero."
        else:
            result.error = prefix + f"the Python code failed: {type(error).__name__}: {error}"
    return result
