"""The list of companies to assess: an uploaded file, or names and ISINs pasted in."""
from __future__ import annotations

import io
import re
from dataclasses import dataclass, field

import pandas as pd

from .columns import DataFileError, clean, find_column, read_table
from .matching import clean_isin

NAME_ALIASES = ("company name", "name", "company", "constituent", "security", "issuer", "security name")


@dataclass
class Entry:
    name: str = ""
    isin: str = ""
    lei: str = ""
    ticker: str = ""
    sector: str = ""
    weight: float | None = None
    enrichment: dict = field(default_factory=dict)   # which identifiers were filled in, and by which service

    @property
    def label(self) -> str:
        return self.name or self.isin or self.ticker or "Unnamed"


def parse_weight(value):
    text = clean(value).replace("%", "").replace(",", "")
    if not text:
        return None
    try:
        number = float(text)
    except ValueError:
        return None
    return number if number >= 0 else None


def from_table(frame: pd.DataFrame) -> list:
    cols = list(frame.columns)
    name_col = find_column(cols, aliases=NAME_ALIASES)
    isin_col = find_column(cols, aliases=("isin", "isin code", "isin id"))
    lei_col = find_column(cols, aliases=("lei", "lei code"))
    ticker_col = find_column(cols, aliases=("ticker", "symbol", "epic", "tidm"))
    sector_col = find_column(cols, aliases=("sector", "industry", "icb sector"))
    weight_col = find_column(cols, aliases=("weight", "weighting", "weight percent", "index weight", "weighting percent"),
                             patterns=[("weight",)])
    if not (name_col or isin_col):
        raise DataFileError("The list needs a company name column or an ISIN column. Columns present: "
                            + ", ".join(map(str, cols)))
    entries = []
    for _, row in frame.iterrows():
        entry = Entry(
            name=clean(row[name_col]) if name_col else "",
            isin=clean_isin(row[isin_col]) if isin_col else "",
            lei=clean(row[lei_col]).upper() if lei_col else "",
            ticker=clean(row[ticker_col]) if ticker_col else "",
            sector=clean(row[sector_col]) if sector_col else "",
            weight=parse_weight(row[weight_col]) if weight_col else None,
        )
        if entry.name or entry.isin:
            entries.append(entry)
    if not entries:
        raise DataFileError("The list contained no companies.")
    return entries


def from_file(source, filename=None) -> list:
    anchors = NAME_ALIASES + ("isin",)
    return from_table(read_table(source, filename, anchors=anchors))


def from_text(text: str) -> list:
    """One company per line. A line that looks like an ISIN is treated as one, otherwise as a name.

    A line may end with a weight after a comma or tab, for example: Shell plc, 8.4
    """
    entries = []
    for line in io.StringIO(text or ""):
        line = line.strip()
        if not line:
            continue
        parts = [p.strip() for p in re.split(r"[\t,;]", line)]
        weight = None
        if len(parts) > 1:
            weight = parse_weight(parts[-1])
            if weight is not None:
                parts = parts[:-1]
        first = parts[0]
        isin = clean_isin(first)
        entries.append(Entry(name="" if isin else first, isin=isin, weight=weight))
    if not entries:
        raise DataFileError("Nothing to assess: paste at least one company name or ISIN.")
    return entries
