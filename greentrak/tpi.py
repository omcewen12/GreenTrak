"""Loader for Transition Pathway Initiative company data.

TPI publishes two things per company: Management Quality (a level from 0 to 5, or 0 to 4 in
the older framework) and Carbon Performance (alignment of targets with benchmarks, by year).
They may arrive as one file or two, so each file is inspected and whatever it holds is used.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

import pandas as pd

from .columns import DataFileError, clean, find_column, find_columns, norm, read_table
from .matching import clean_isin, name_key, unify_keys

NAME_ANCHORS = ("company name", "name", "company", "company names")

# Lower is better aligned
CP_RANK = {"1.5C": 0, "BELOW2": 1, "PARIS": 2, "NATIONAL": 3, "NOT_ALIGNED": 4, "NO_DISCLOSURE": 5}
CP_LABELS = {
    "1.5C": "1.5 degrees", "BELOW2": "Below 2 degrees", "PARIS": "Paris pledges",
    "NATIONAL": "National pledges", "NOT_ALIGNED": "Not aligned", "NO_DISCLOSURE": "No or unsuitable disclosure",
}


@dataclass
class TpiData:
    table: pd.DataFrame
    mappings: list = field(default_factory=list)
    warnings: list = field(default_factory=list)
    filenames: list = field(default_factory=list)
    vintage: str = ""
    mq_count: int = 0
    cp_count: int = 0


def parse_level(value):
    """MQ level from text such as 'Level 4', '4', 4.0 or '4STAR'. None if absent or out of range."""
    text = clean(value)
    if not text:
        return None
    match = re.search(r"\d", text)
    if not match:
        return None
    level = int(match.group())
    return level if 0 <= level <= 5 else None


def parse_alignment(value):
    t = norm(value)
    if not t:
        return None
    if "unsuitable" in t or "no disclosure" in t or "no or" in t:
        return "NO_DISCLOSURE"
    if "not aligned" in t:
        return "NOT_ALIGNED"
    if "1 5" in t:
        return "1.5C"
    if "below" in t or "well below" in t:
        return "BELOW2"
    if "national" in t:
        return "NATIONAL"
    if "paris" in t:
        return "PARIS"
    return None


def _parse_file(source, filename):
    raw = read_table(source, filename, anchors=NAME_ANCHORS)
    cols = list(raw.columns)
    mapping = {
        "name": find_column(cols, aliases=NAME_ANCHORS),
        "isin": find_column(cols, aliases=("isin", "isin code")),
        "sector": find_column(cols, aliases=("sector", "industry")),
        "mq": find_column(
            cols,
            aliases=("management quality level", "mq level", "management quality score", "mq score",
                     "management quality", "level"),
            patterns=[("management", "quality")],
            exclude=("indicator", "question"),
        ),
        "mq_date": find_column(cols, aliases=("assessment date", "latest assessment date", "date", "publication date")),
    }
    cp_cols = find_columns(cols, patterns=[("carbon", "performance")], exclude=("method", "unit"))
    cp_cols = [c for c in cp_cols if re.search(r"20\d\d", str(c))]
    mapping["cp"] = cp_cols
    if not mapping["name"]:
        raise DataFileError("No company name column found. Columns present: " + ", ".join(map(str, cols)))
    if not mapping["mq"] and not cp_cols:
        raise DataFileError(
            "This file has neither a Management Quality level nor Carbon Performance columns. "
            "Columns present: " + ", ".join(map(str, cols))
        )

    def get(row, key):
        col = mapping.get(key)
        return clean(row[col]) if col else ""

    records = []
    for _, row in raw.iterrows():
        name = get(row, "name")
        if not name:
            continue
        alignments = {}
        for col in cp_cols:
            value = parse_alignment(row[col])
            if value:
                alignments[re.search(r"20\d\d", str(col)).group()] = value
        latest_year = max(alignments) if alignments else ""
        records.append({
            "name": name,
            "name_key": name_key(name),
            "isin": clean_isin(get(row, "isin")),
            "sector": get(row, "sector"),
            "mq_level": parse_level(row[mapping["mq"]]) if mapping["mq"] else None,
            "mq_date": get(row, "mq_date"),
            "cp_alignment": alignments.get(latest_year, ""),
            "cp_year": latest_year,
            "cp_all": alignments,
        })
    return pd.DataFrame(records), mapping


def load_tpi(sources, filenames=None) -> TpiData:
    """Load one or more TPI files and merge them by company."""
    sources = list(sources) if isinstance(sources, (list, tuple)) else [sources]
    filenames = list(filenames) if filenames else [None] * len(sources)
    frames, mappings, warnings, names = [], [], [], []
    for source, filename in zip(sources, filenames):
        try:
            frame, mapping = _parse_file(source, filename)
        except DataFileError as error:
            label = filename or getattr(source, "name", "file")
            raise DataFileError(f"{label}: {error}") from error
        frames.append(frame)
        mappings.append(mapping)
        names.append(filename or getattr(source, "name", "") or "")
    if not frames:
        raise DataFileError("No TPI files were provided.")

    combined = pd.concat(frames, ignore_index=True)
    combined["_key"] = unify_keys(combined)

    def first_value(series):
        for value in series:
            if value is None or (isinstance(value, float) and pd.isna(value)):
                continue
            if isinstance(value, (str, dict)) and not value:
                continue
            return value
        return None

    merged = combined.groupby("_key", sort=False).agg({
        "name": "first", "name_key": "first", "isin": first_value, "sector": first_value,
        "mq_level": first_value, "mq_date": first_value, "cp_alignment": first_value,
        "cp_year": first_value, "cp_all": first_value,
    }).reset_index(drop=True)
    merged["isin"] = merged["isin"].fillna("")
    merged["sector"] = merged["sector"].fillna("")
    merged["mq_date"] = merged["mq_date"].fillna("")
    merged["cp_alignment"] = merged["cp_alignment"].fillna("")
    merged["cp_year"] = merged["cp_year"].fillna("")
    merged["cp_all"] = merged["cp_all"].apply(lambda v: v if isinstance(v, dict) else {})
    merged["lei"] = ""

    if not any(m["isin"] for m in mappings):
        warnings.append("No ISIN column in the TPI data, so companies will be matched by name only.")
    dates = [d for d in merged["mq_date"] if d]
    return TpiData(
        merged, mappings, warnings, names,
        vintage=max(dates) if dates else "",
        mq_count=int(merged["mq_level"].notna().sum()),
        cp_count=int((merged["cp_alignment"] != "").sum()),
    )
