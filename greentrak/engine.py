"""Ties the loaders, the matcher and the scoring together."""
from __future__ import annotations

from datetime import datetime, timezone

from .matching import Match, Matcher
from .scoring import assess, summarise
from .sbti import SbtiData
from .tpi import TpiData


def _record(table, match: Match):
    if not match.found:
        return None
    return table.iloc[match.row].to_dict()


def _gate(match: Match, entry, source: str, confirmed) -> Match:
    """A partial name match is only a suggestion until the user confirms it for this company and source."""
    if match.method != "name_partial":
        return match
    if (entry.label.strip().lower(), source) in confirmed:
        return Match(match.row, "name_confirmed", match.score)
    return Match(match.row, "suggested", match.score)


def run_assessment(entries, sbti: SbtiData | None, tpi: TpiData | None, claim_key=None, use_weights=True,
                   enrichment=None, confirmed=None) -> dict:
    """Assess every entry. Returns the assessments, the summary and the data vintage.

    ``confirmed`` is a set of (company label in lower case, "sbti" or "tpi") pairs the user has accepted
    as partial name matches. Without confirmation, a partial match is shown but never used for a rating."""
    confirmed = confirmed or set()
    sbti_matcher = Matcher(sbti.table) if sbti is not None else None
    tpi_matcher = Matcher(tpi.table) if tpi is not None else None
    results = []
    for entry in entries:
        sbti_match = sbti_matcher.match(entry.name, entry.isin, entry.lei) if sbti_matcher else Match(None, "none", 0.0)
        tpi_match = tpi_matcher.match(entry.name, entry.isin, entry.lei) if tpi_matcher else Match(None, "none", 0.0)
        sbti_match, tpi_match = _gate(sbti_match, entry, "sbti", confirmed), _gate(tpi_match, entry, "tpi", confirmed)
        results.append(assess(
            entry,
            _record(sbti.table, sbti_match) if sbti is not None else None,
            _record(tpi.table, tpi_match) if tpi is not None else None,
            sbti_match, tpi_match, claim_key,
            sbti_loaded=sbti is not None, tpi_loaded=tpi is not None,
        ))
        for source, match, data in (("sbti", sbti_match, sbti), ("tpi", tpi_match, tpi)):
            if match.method == "suggested":
                results[-1].suggested[source] = str(data.table.iloc[match.row]["name"])
    return {
        "assessments": results,
        "summary": summarise(results, use_weights),
        "generated_at": datetime.now(timezone.utc).strftime("%d %b %Y %H:%M UTC"),
        "sbti_file": sbti.filename if sbti else "",
        "sbti_vintage": sbti.vintage if sbti else "",
        "tpi_files": tpi.filenames if tpi else [],
        "tpi_vintage": tpi.vintage if tpi else "",
        "enrichment": enrichment,
        "sbti_rows": len(sbti.table) if sbti else 0,
        "tpi_rows": len(tpi.table) if tpi else 0,
    }
