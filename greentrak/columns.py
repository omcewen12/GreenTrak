"""Reading messy real world files.

SBTi and TPI change their download layouts from time to time, so nothing here assumes one exact
set of column names. Columns are found by matching normalised words, the header row is found
by scanning the top of each sheet, and every loader reports what it found so a person can see
exactly how their file was read.
"""
from __future__ import annotations

import io
import re
import unicodedata
from pathlib import Path

import pandas as pd


class DataFileError(ValueError):
    """A file could not be read or did not look like the expected data."""


def norm(text) -> str:
    """Lower case, accents removed, anything that is not a letter or digit becomes one space."""
    if text is None:
        return ""
    s = unicodedata.normalize("NFKD", str(text)).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", " ", s.casefold()).strip()


def find_column(columns, aliases=(), patterns=(), exclude=()):
    """Return the first column that matches an exact alias, then any pattern of words.

    Aliases are whole normalised names. A pattern is a tuple of words that must all appear in
    the column name. Columns containing any word in ``exclude`` are skipped.
    """
    normed = {c: norm(c) for c in columns}
    skip = [norm(x) for x in exclude]
    for alias in aliases:
        a = norm(alias)
        for col, n in normed.items():
            if n == a and not any(x in n for x in skip):
                return col
    for words in patterns:
        needed = [norm(w) for w in words]
        for col, n in normed.items():
            if all(w in n for w in needed) and not any(x in n for x in skip):
                return col
    return None


def find_columns(columns, patterns, exclude=()):
    """All columns matching any pattern, in their original order."""
    skip = [norm(x) for x in exclude]
    found = []
    for col in columns:
        n = norm(col)
        if any(x in n for x in skip):
            continue
        if any(all(norm(w) in n for w in words) for words in patterns):
            found.append(col)
    return found


def _raw_bytes(source) -> bytes:
    if isinstance(source, (str, Path)):
        return Path(source).read_bytes()
    if hasattr(source, "seek"):
        try:
            source.seek(0)
        except Exception:
            pass
    data = source.read()
    return data.encode() if isinstance(data, str) else data


def _csv_frame(text: str) -> pd.DataFrame:
    """Read CSV text into a grid of strings. The separator is chosen only from the usual ones, so a one column
    list of names containing '&' or '-' is not split on them, and ragged rows are padded rather than rejected."""
    import csv
    sample = text[:20000]
    try:
        delimiter = csv.Sniffer().sniff(sample, delimiters=",;\t|").delimiter
    except csv.Error:
        delimiter = ","
    try:
        rows = list(csv.reader(io.StringIO(text), delimiter=delimiter))
    except csv.Error as error:
        raise DataFileError(f"Could not read the CSV file: {error}") from error
    width = max((len(r) for r in rows), default=0)
    if not width:
        return pd.DataFrame()
    return pd.DataFrame([[(c if c != "" else None) for c in r] + [None] * (width - len(r)) for r in rows], dtype=object)


def _frames(source, filename):
    name = (filename or getattr(source, "name", None) or str(source)).lower()
    raw = _raw_bytes(source)
    if name.endswith((".xlsx", ".xlsm")):
        try:
            return pd.read_excel(io.BytesIO(raw), sheet_name=None, header=None, dtype=object)
        except Exception as error:
            raise DataFileError(f"Could not open the Excel file: {error}") from error
    if name.endswith((".csv", ".txt")):
        for encoding in ("utf-8-sig", "latin-1"):
            try:
                text = raw.decode(encoding)
                break
            except UnicodeDecodeError:
                continue
        frame = _csv_frame(text)
        return {"csv": frame}
    raise DataFileError("Use an .xlsx or .csv file. Old .xls files should be saved as .xlsx first.")


def read_table(source, filename=None, anchors=("company name", "name", "company"), scan_rows=20):
    """Read the first sheet with a recognisable header row, wherever that row sits.

    ``anchors`` are normalised header words, and one of them must appear in the header row.
    Returns a DataFrame of text values with clean column names.
    """
    wanted = {norm(a) for a in anchors}
    best = None
    for frame in _frames(source, filename).values():
        if frame is None or frame.empty:
            continue
        for index in range(min(scan_rows, len(frame))):
            cells = {norm(v) for v in frame.iloc[index].tolist() if v is not None and not pd.isna(v)}
            if cells & wanted:
                size = len(frame) - index
                if best is None or size > best[0]:
                    best = (size, frame, index)
                break
    if best is None:
        raise DataFileError(
            "Could not find a header row with a company name column. Expected a column such as "
            + ", ".join(sorted(anchors)) + "."
        )
    _, frame, index = best
    header = []
    seen = {}
    for i, value in enumerate(frame.iloc[index].tolist()):
        label = "" if value is None or pd.isna(value) else str(value).strip()
        label = label or f"column_{i}"
        seen[label] = seen.get(label, 0) + 1
        header.append(label if seen[label] == 1 else f"{label}_{seen[label]}")
    body = frame.iloc[index + 1:].copy()
    body.columns = header
    body = body.dropna(how="all")
    return body.reset_index(drop=True)


def clean(value) -> str:
    """Text value with missing markers removed."""
    if value is None:
        return ""
    try:
        if pd.isna(value):
            return ""
    except (TypeError, ValueError):
        pass
    text = str(value).strip()
    return "" if text.casefold() in {"nan", "none", "n/a", "na", "-", "null"} else text
