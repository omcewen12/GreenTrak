"""Compare how much climate evidence exists across several lists, such as different indexes.

Each list is rated against the same SBTi and TPI files, so the figures are directly comparable.
The lists come from the user. GreenTrak does not ship index membership.
"""
from __future__ import annotations

import io
import os

from .columns import DataFileError
from .engine import run_assessment
from .universe import from_file


def list_name(filename: str) -> str:
    stem = os.path.splitext(os.path.basename(filename or "list"))[0]
    return stem.replace("_", " ").replace("-", " ").strip() or "list"


def lists_from_files(files) -> tuple:
    """files is a list of (filename, bytes). Returns (lists_by_name, problems). A bad file never stops the rest."""
    lists, problems = {}, []
    for filename, raw in files:
        name = list_name(filename)
        base, n = name, 2
        while name in lists:
            name, n = f"{base} {n}", n + 1
        try:
            lists[name] = from_file(io.BytesIO(raw), filename)
        except DataFileError as error:
            problems.append(f"{filename}: {error}")
    return lists, problems


def compare(lists: dict, sbti, tpi, use_weights: bool = True) -> list:
    """One row per list. Shares are 0 to 1. TPI columns appear only when a TPI file is loaded."""
    rows = []
    for name, entries in lists.items():
        summary = run_assessment(entries, sbti, tpi, None, use_weights)["summary"]
        row = {
            "List": name,
            "Companies": summary["count"],
            "Weighted": summary["weighted"],
            "Validated target": summary["share_validated"],
            "Committed only": summary["share_committed"],
            "Validated or committed": summary["share_validated"] + summary["share_committed"],
            "Lapsed or removed": summary["share_lapsed"],
            "No SBTi record": summary["share_no_sbti"],
            "Name unclear": summary["share_ambiguous"],
            "Matches to confirm": summary["needs_check"],
        }
        if tpi is not None:
            row["TPI governance"] = summary["share_with_mq"]
            row["TPI pathway"] = summary["share_with_cp"]
        rows.append(row)
    return rows
