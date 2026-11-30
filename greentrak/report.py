"""Tables and downloads: flat rows, JSON and a Markdown working paper."""
from __future__ import annotations

import json

from .scoring import DIMENSIONS
from .tpi import CP_LABELS

LIMITATIONS = [
    "The ratings are built from two public sources only: the SBTi target dashboard and TPI assessments. "
    "They show what those sources say, not a full view of a company's climate performance.",
    "A company missing from a source is shown as a gap, never as a pass. Not being on the SBTi list is not proof "
    "of no climate action, and many companies have no TPI assessment.",
    "TPI Carbon Performance covers a limited set of high emitting sectors, so the emissions pathway dimension "
    "will be blank for many companies.",
    "Matching uses ISIN and LEI first, then cleaned names. Matches made on name similarity are labelled and "
    "should be confirmed.",
    "Thresholds (for example Management Quality level 4 for green) are judgement calls set out in the method note. "
    "They are not an official SBTi or TPI rating.",
    "Claim checks test a claim against the evidence only. They are an aid to review and do not decide whether a "
    "statement breaches the FCA anti-greenwashing rule or any other requirement.",
    "Check the terms of use of each data provider before sharing or republishing their data.",
]


def rows(assessments) -> list:
    """One flat dictionary per company, suitable for a table or a CSV."""
    out = []
    for a in assessments:
        sbti, tpi = a.sbti or {}, a.tpi or {}
        row = {
            "Company": a.entry.label,
            "ISIN": a.entry.isin,
            "LEI": a.entry.lei,
            "Weight %": a.entry.weight,
            "Overall": a.overall,
            "SBTi status": sbti.get("state", "no record") if a.sbti else "no record",
            "Net zero validated": bool(sbti.get("net_zero_validated")) if a.sbti else False,
            "TPI MQ level": tpi.get("mq_level") if a.tpi else None,
            "TPI carbon performance": CP_LABELS.get(tpi.get("cp_alignment", ""), "") if a.tpi else "",
        }
        for key, label in DIMENSIONS:
            row[label] = a.dimensions[key]["rag"]
        if a.claim:
            row["Claim verdict"] = a.claim["verdict"]
        row["SBTi match"] = a.sbti_match.method
        row["TPI match"] = a.tpi_match.method
        row["Identifiers added"] = ", ".join(f"{k} from {v}" for k, v in a.entry.enrichment.items())
        out.append(row)
    return out


def to_json(run: dict) -> str:
    payload = {
        "generated_at": run["generated_at"],
        "data": {
            "sbti_file": run["sbti_file"], "sbti_vintage": run["sbti_vintage"], "sbti_rows": run["sbti_rows"],
            "tpi_files": run["tpi_files"], "tpi_vintage": run["tpi_vintage"], "tpi_rows": run["tpi_rows"],
        },
        "summary": run["summary"],
        "identifier_lookup": run.get("enrichment"),
        "companies": [a.to_dict() for a in run["assessments"]],
        "limitations": LIMITATIONS,
    }
    return json.dumps(payload, indent=2, default=str)


def _pct(value: float) -> str:
    return f"{value * 100:.0f}%"


def _lookup_lines(info):
    if not info:
        return []
    line = (f"- Identifier lookup (GLEIF and OpenFIGI, ISINs only): {info['checked']} ISINs checked, "
            f"{info['lei_added']} LEIs added, {info['names_added']} names added, {info['tickers_added']} tickers added")
    if info.get("lei_lapsed"):
        line += f", {info['lei_lapsed']} of the LEIs are not in an issued state"
    lines = [line + "."]
    for error in info.get("errors", []):
        lines.append(f"- Lookup problem: {error}")
    return lines


def to_markdown(run: dict) -> str:
    s = run["summary"]
    basis = "weighted by the weights supplied" if s["weighted"] else "equal weighted"
    lines = [
        "# GreenTrak evidence working paper",
        "",
        f"Generated {run['generated_at']}. Companies assessed: {s['count']} ({basis}).",
        "",
        "## Data used",
        f"- SBTi file: {run['sbti_file'] or 'not loaded'} ({run['sbti_rows']} companies, latest date {run['sbti_vintage'] or 'not stated'})",
        f"- TPI files: {', '.join(run['tpi_files']) or 'not loaded'} ({run['tpi_rows']} companies, latest date {run['tpi_vintage'] or 'not stated'})",
        *_lookup_lines(run.get("enrichment")),
        "",
        "## Summary",
        f"- Overall rating: {_pct(s['overall_share']['GREEN'])} green, {_pct(s['overall_share']['AMBER'])} amber, "
        f"{_pct(s['overall_share']['RED'])} red",
        f"- Validated SBTi targets: {_pct(s['share_validated'])}; committed only: {_pct(s['share_committed'])}; "
        f"lapsed: {_pct(s['share_lapsed'])}; no record: {_pct(s['share_no_sbti'])}",
        f"- With a TPI Management Quality assessment: {_pct(s['share_with_mq'])}",
        f"- With a TPI Carbon Performance benchmark: {_pct(s['share_with_cp'])}",
        f"- Matches made on name similarity that need confirming: {s['needs_check']}",
        "",
        "## Companies",
        "",
    ]
    for a in run["assessments"]:
        lines.append(f"### {a.entry.label} ({a.overall})")
        for key, label in DIMENSIONS:
            d = a.dimensions[key]
            lines.append(f"- {label}: {d['rag']}. {'; '.join(d['reasons'])}")
        if a.claim:
            lines.append(f"- Claim tested ({a.claim['claim']}): {a.claim['verdict']}. {a.claim['detail']}")
        for note in a.notes:
            lines.append(f"- Note: {note}")
        lines.append("")
    lines.append("## Limitations")
    lines.extend(f"- {item}" for item in LIMITATIONS)
    return "\n".join(lines) + "\n"
