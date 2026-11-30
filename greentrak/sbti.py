"""Loader for the SBTi target dashboard download.

The loader does not depend on exact column names. It reports which columns it used, and it
raises a clear error that lists the columns it found if it cannot identify the essentials.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

import pandas as pd

from .columns import DataFileError, clean, find_column, norm, read_table
from .matching import clean_isin, name_key, unify_keys

NAME_ANCHORS = ("company name", "name", "company", "organisation", "organization", "entity")
STATE_RANK = {"validated": 3, "committed": 2, "lapsed": 1, "none": 0}


@dataclass
class SbtiData:
    table: pd.DataFrame
    mapping: dict
    warnings: list = field(default_factory=list)
    rows_in: int = 0
    vintage: str = ""
    filename: str = ""


def state_from_text(text) -> str | None:
    """Turn a status phrase into validated, committed or lapsed. None if it says nothing useful."""
    t = norm(text)
    if not t:
        return None
    if any(word in t for word in ("remov", "expir", "withdr", "lapse")):
        return "lapsed"
    if "commit" in t:
        return "committed"
    if re.search(r"\btargets? set\b|validated|approved|verified", t):
        return "validated"
    return None


def _one_class(text) -> str:
    t = norm(text)
    if not t:
        return ""
    if "1 5" in t:
        return "1.5C"
    if "well" in t and "2" in t:
        return "WB2C"
    if re.search(r"(?<!\d)2(?!\d)", t):
        return "2C"
    return ""


_CLASS_WEAKNESS = {"1.5C": 1, "WB2C": 2, "2C": 3}


def classification(text) -> str:
    """Temperature class of a target. Where the file gives several, such as '1.5°C/Well-below 2°C'
    for scope 1 and 2 plus scope 3, the weakest one is used so a company is never flattered."""
    classes = [c for c in (_one_class(part) for part in str(text or "").split("/")) if c]
    return max(classes, key=_CLASS_WEAKNESS.get) if classes else ""


def load_sbti(source, filename=None) -> SbtiData:
    raw = read_table(source, filename, anchors=NAME_ANCHORS)
    cols = list(raw.columns)
    mapping = {
        "name": find_column(cols, aliases=NAME_ANCHORS),
        "isin": find_column(cols, aliases=("isin", "isin id", "isin code")),
        "lei": find_column(cols, aliases=("lei", "lei id", "lei code")),
        "country": find_column(cols, aliases=("country", "location", "hq country", "headquarters")),
        "sector": find_column(cols, aliases=("sector", "industry")),
        "near_status": find_column(cols, patterns=[("near", "term", "status")]),
        "near_class": find_column(cols, patterns=[("near", "term", "classification")]),
        "near_year": find_column(cols, patterns=[("near", "term", "year")]),
        "nz_status": find_column(cols, patterns=[("net", "zero", "status")]),
        "nz_year": find_column(cols, patterns=[("net", "zero", "year")]),
        "status": find_column(cols, aliases=("status", "target status", "sbti status", "action")),
        "date": find_column(cols, aliases=("date updated", "date", "last updated", "update date")),
        "reason": find_column(cols, aliases=("status reason", "reason")),
    }
    warnings = []
    if not mapping["name"]:
        raise DataFileError("No company name column found. Columns present: " + ", ".join(map(str, cols)))
    if not (mapping["near_status"] or mapping["nz_status"] or mapping["status"]):
        raise DataFileError(
            "Could not find a target status column (for example 'Near term target status'). "
            "Columns present: " + ", ".join(map(str, cols))
        )
    if not (mapping["isin"] or mapping["lei"]):
        warnings.append("No ISIN or LEI column, so companies will be matched by name only.")

    def get(row, key):
        col = mapping.get(key)
        return clean(row[col]) if col else ""

    records = []
    for _, row in raw.iterrows():
        name = get(row, "name")
        if not name:
            continue
        near_text, nz_text, any_text = get(row, "near_status"), get(row, "nz_status"), get(row, "status")
        near_state = state_from_text(near_text) or (state_from_text(any_text) if not mapping["near_status"] else None)
        nz_state = state_from_text(nz_text)
        reason = get(row, "reason")
        withdrawn = bool(re.search(r"withdrawn target", norm(reason)))
        if withdrawn and near_state == "validated":
            near_state = "lapsed"          # the file still says validated, but its own reason says the target was withdrawn
        states = [s for s in (near_state, nz_state, state_from_text(any_text)) if s]
        state = max(states, key=STATE_RANK.get) if states else "none"
        records.append({
            "name": name,
            "name_key": name_key(name),
            "isin": clean_isin(get(row, "isin")),
            "lei": get(row, "lei").upper(),
            "country": get(row, "country"),
            "sector": get(row, "sector"),
            "state": state,
            "near_term_validated": near_state == "validated",
            "net_zero_validated": nz_state == "validated",
            "near_status": near_text or any_text,
            "nz_status": nz_text,
            "near_class": classification(get(row, "near_class")),
            "near_year": get(row, "near_year"),
            "nz_year": get(row, "nz_year"),
            "date": get(row, "date"),
            "target_withdrawn": withdrawn,
            "status_reason": reason,
        })
    if not records:
        raise DataFileError("The SBTi file contained no company rows.")

    table = pd.DataFrame(records)
    table["_rank"] = table["state"].map(STATE_RANK)
    table["_key"] = unify_keys(table)
    table = (table.sort_values("_rank", ascending=False, kind="stable")
                  .drop_duplicates("_key").drop(columns=["_rank", "_key"]).reset_index(drop=True))
    dates = [d for d in table["date"] if d]
    return SbtiData(table, mapping, warnings, rows_in=len(raw), vintage=max(dates) if dates else "",
                    filename=filename or getattr(source, "name", "") or "")
