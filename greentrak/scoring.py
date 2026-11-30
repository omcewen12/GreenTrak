"""Red, amber and green ratings for each company, built from evidence only.

Four dimensions are rated. A company's overall rating is the worst of the dimensions that could
be rated. Nothing is ever rated green because data is missing: missing evidence is shown as
NA on its own dimension and pulls the Evidence coverage dimension down instead.

The thresholds below are judgement calls, written out here and in the app's method note so that
every colour can be traced and argued with. They are not an official SBTi or TPI rating.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field

from .matching import Match
from .tpi import CP_LABELS
from .universe import Entry

DIMENSIONS = [
    ("commitment", "Target commitment"),
    ("governance", "Climate governance"),
    ("performance", "Emissions pathway"),
    ("coverage", "Evidence coverage"),
]
RAG_ORDER = {"GREEN": 0, "AMBER": 1, "RED": 2}

# Governance: TPI Management Quality level
MQ_GREEN_AT = 4
MQ_AMBER_AT = 3

CLAIMS = {
    "sbt": "Has science based targets",
    "netzero": "Has a net zero commitment",
    "paris": "Aligned with Paris or 1.5 degrees",
    "governance": "Has strong climate governance",
}
VERDICT_RAG = {"SUPPORTED": "GREEN", "PARTLY": "AMBER", "CONTRADICTED": "RED", "UNTESTABLE": "NA"}


@dataclass
class Assessment:
    entry: Entry
    sbti: dict | None
    tpi: dict | None
    sbti_match: Match
    tpi_match: Match
    dimensions: dict = field(default_factory=dict)
    overall: str = "AMBER"
    overall_reasons: list = field(default_factory=list)
    notes: list = field(default_factory=list)
    claim: dict | None = None
    suggested: dict = field(default_factory=dict)   # {"sbti": name} where a possible match awaits confirmation

    def to_dict(self) -> dict:
        return {
            "name": self.entry.label,
            "isin": self.entry.isin,
            "lei": self.entry.lei,
            "identifiers_added": self.entry.enrichment,
            "weight": self.entry.weight,
            "overall": self.overall,
            "overall_reasons": self.overall_reasons,
            "dimensions": self.dimensions,
            "sbti_state": (self.sbti or {}).get("state", "none"),
            "sbti_match": {"method": self.sbti_match.method, "score": self.sbti_match.score},
            "tpi_mq_level": (self.tpi or {}).get("mq_level"),
            "tpi_cp_alignment": (self.tpi or {}).get("cp_alignment", ""),
            "tpi_match": {"method": self.tpi_match.method, "score": self.tpi_match.score},
            "claim": self.claim,
            "notes": self.notes,
            "suggested_matches": self.suggested,
        }


def _commitment(rec, loaded=True, unsure=None):
    if not loaded:
        return "NA", ["SBTi file not loaded"]
    if unsure:
        return "NA", [unsure]
    if rec is None:
        return "AMBER", ["No SBTi target or commitment on record (absence is not proof of no climate action)"]
    state = rec["state"]
    extra = " and a validated net zero target" if rec.get("net_zero_validated") else ""
    if state == "validated":
        cls = rec.get("near_class", "")
        if cls == "2C":
            return "AMBER", [f"Validated near term target at a 2 degree level{extra}"]
        label = {"1.5C": "1.5 degree ", "WB2C": "well below 2 degree "}.get(cls, "")
        return "GREEN", [f"Validated {label}near term target{extra}"]
    if state == "committed":
        return "AMBER", ["Committed to set a target but none validated yet"]
    if state == "lapsed":
        why = rec.get("status_reason", "")
        return "RED", ["Commitment or target has been removed or has expired" + (f" (SBTi reason: {why})" if why else "")]
    return "AMBER", ["On the SBTi list without a validated target or commitment"]


def _governance(rec, loaded=True, unsure=None):
    if not loaded:
        return "NA", ["TPI file not loaded"]
    if unsure:
        return "NA", [unsure]
    level = None if rec is None else rec.get("mq_level")
    if level is None or level != level:  # None or NaN
        return "NA", ["No TPI Management Quality assessment"]
    level = int(level)
    if level >= MQ_GREEN_AT:
        return "GREEN", [f"TPI Management Quality level {level}"]
    if level >= MQ_AMBER_AT:
        return "AMBER", [f"TPI Management Quality level {level}"]
    return "RED", [f"TPI Management Quality level {level}, below strategic planning"]


def _performance(rec, loaded=True, unsure=None):
    if not loaded:
        return "NA", ["TPI file not loaded"]
    if unsure:
        return "NA", [unsure]
    alignment = "" if rec is None else rec.get("cp_alignment", "")
    if not alignment:
        return "NA", ["No TPI Carbon Performance benchmark for this company"]
    year = rec.get("cp_year", "")
    text = f"{CP_LABELS[alignment]} by {year}" if year else CP_LABELS[alignment]
    if alignment in ("1.5C", "BELOW2"):
        return "GREEN", [f"TPI Carbon Performance: {text}"]
    if alignment in ("PARIS", "NATIONAL", "NO_DISCLOSURE"):
        reason = "no suitable disclosure to benchmark" if alignment == "NO_DISCLOSURE" else "not aligned with a 2 degree path"
        return "AMBER", [f"TPI Carbon Performance: {text} ({reason})"]
    return "RED", [f"TPI Carbon Performance: {text}"]


def _unsure(match, source):
    """Why a match cannot be used yet, or None if it can."""
    if match.method == "ambiguous":
        return f"Could not tell which {source} entry is this company (several fit). Add an ISIN"
    if match.method == "suggested":
        return f"A possible {source} match needs confirming before it is used (see the Coverage tab)"
    return None


def _coverage(sbti, tpi, sbti_loaded=True, tpi_loaded=True, uncertain=False):
    if not (sbti_loaded and tpi_loaded):
        return "NA", ["Both evidence files are needed to judge coverage"]
    if uncertain:
        return "NA", ["Match uncertain, so coverage cannot be judged"]
    missing = []
    if sbti is None:
        missing.append("no SBTi record")
    if tpi is None or tpi.get("mq_level") is None or tpi.get("mq_level") != tpi.get("mq_level"):
        missing.append("no TPI Management Quality")
    if tpi is None or not tpi.get("cp_alignment"):
        missing.append("no TPI Carbon Performance")
    have = 3 - len(missing)
    if have == 3:
        return "GREEN", ["Evidence found in SBTi, TPI Management Quality and TPI Carbon Performance"]
    return ("AMBER" if have == 2 else "RED"), ["Evidence gaps: " + ", ".join(missing)]


def evaluate_claim(claim_key: str, sbti, tpi) -> dict:
    label = CLAIMS[claim_key]
    state = (sbti or {}).get("state", "none")

    def result(verdict, detail):
        return {"claim": label, "verdict": verdict, "rag": VERDICT_RAG[verdict], "detail": detail}

    if claim_key == "sbt":
        if state == "validated":
            return result("SUPPORTED", "SBTi has validated a target.")
        if state == "committed":
            return result("PARTLY", "Committed to set a target, but SBTi has not validated one.")
        if state == "lapsed":
            return result("CONTRADICTED", "The SBTi commitment or target has been removed or has expired.")
        return result("CONTRADICTED", "No SBTi target or commitment on record.")
    if claim_key == "netzero":
        if (sbti or {}).get("net_zero_validated"):
            return result("SUPPORTED", "SBTi has validated a net zero target.")
        if state == "validated":
            return result("PARTLY", "A near term target is validated, but no validated net zero target is on record.")
        if state == "committed":
            return result("PARTLY", "Committed to SBTi targets, none validated yet.")
        return result("CONTRADICTED", "No SBTi net zero target or commitment on record.")
    if claim_key == "paris":
        alignment = (tpi or {}).get("cp_alignment", "")
        if alignment == "1.5C":
            return result("SUPPORTED", "TPI finds the company's targets aligned with a 1.5 degree benchmark.")
        if alignment in ("BELOW2", "PARIS", "NATIONAL"):
            return result("PARTLY", f"TPI finds alignment at the level of: {CP_LABELS[alignment]}.")
        if alignment == "NOT_ALIGNED":
            return result("CONTRADICTED", "TPI finds the company's targets not aligned with the benchmark.")
        if (sbti or {}).get("near_class") == "1.5C":
            return result("PARTLY", "SBTi classifies the target at 1.5 degrees, but there is no independent TPI benchmark.")
        return result("UNTESTABLE", "No TPI Carbon Performance benchmark exists for this company.")
    if claim_key == "governance":
        level = (tpi or {}).get("mq_level")
        if level is None or level != level:
            return result("UNTESTABLE", "No TPI Management Quality assessment.")
        level = int(level)
        if level >= MQ_GREEN_AT:
            return result("SUPPORTED", f"TPI Management Quality level {level}.")
        if level >= MQ_AMBER_AT:
            return result("PARTLY", f"TPI Management Quality level {level}.")
        return result("CONTRADICTED", f"TPI Management Quality level {level}, below strategic planning.")
    raise KeyError(claim_key)


def assess(entry, sbti, tpi, sbti_match, tpi_match, claim_key=None, sbti_loaded=True, tpi_loaded=True) -> Assessment:
    result = Assessment(entry, sbti, tpi, sbti_match, tpi_match)
    sbti_unsure = _unsure(sbti_match, "SBTi") if sbti_loaded else None
    tpi_unsure = _unsure(tpi_match, "TPI") if tpi_loaded else None
    sbti_amb, tpi_amb = bool(sbti_unsure), bool(tpi_unsure)
    rated = {
        "commitment": _commitment(sbti, sbti_loaded, sbti_unsure),
        "governance": _governance(tpi, tpi_loaded, tpi_unsure),
        "performance": _performance(tpi, tpi_loaded, tpi_unsure),
        "coverage": _coverage(sbti, tpi, sbti_loaded, tpi_loaded, sbti_amb or tpi_amb),
    }
    for key, label in DIMENSIONS:
        rag, reasons = rated[key]
        result.dimensions[key] = {"label": label, "rag": rag, "reasons": reasons}
    scored = [d for d in result.dimensions.values() if d["rag"] != "NA"]
    if not scored:
        result.overall, result.overall_reasons = "NA", ["Nothing could be rated"]
    else:
        worst = max((d["rag"] for d in scored), key=RAG_ORDER.get)
        result.overall = worst
        result.overall_reasons = [d["label"] for d in scored if d["rag"] == worst] if worst != "GREEN" else []
        if worst == "GREEN" and len(scored) < 2:
            result.overall, result.overall_reasons = "AMBER", ["Only one dimension could be rated, so green is not given"]
    for name, match in (("SBTi", sbti_match), ("TPI", tpi_match)):
        if match.needs_check:
            result.notes.append(f"{name} matched by name similarity ({match.score}). Confirm this is the same company.")
        elif match.method == "ambiguous":
            result.notes.append(f"{name}: more than one similar name, so no match was made. Add an ISIN to fix this.")
        elif match.method == "suggested":
            result.notes.append(f"{name}: a possible match was found on part of the name but is not used until you confirm it.")
    if claim_key:
        result.claim = evaluate_claim(claim_key, sbti, tpi)
        needs_sbti = claim_key in ("sbt", "netzero")
        needs_tpi = claim_key == "governance" or (claim_key == "paris" and not (sbti or {}).get("near_class") == "1.5C")
        reason = None
        if needs_sbti and not sbti_loaded or needs_tpi and not tpi_loaded:
            reason = "The evidence file needed for this claim is not loaded."
        elif needs_sbti and sbti_amb or (claim_key in ("paris", "governance") and tpi_amb):
            reason = "The evidence cannot be tied to this company yet (ambiguous or unconfirmed match). Add an ISIN or confirm the match."
        if reason:
            result.claim = {"claim": CLAIMS[claim_key], "verdict": "UNTESTABLE", "rag": VERDICT_RAG["UNTESTABLE"], "detail": reason}
    return result


def summarise(assessments: list, use_weights: bool = True) -> dict:
    """Counts and shares for a whole list. Shares are weighted only if every weight is present."""
    n = len(assessments)
    weights = [a.entry.weight for a in assessments]
    weighted = use_weights and n > 0 and all(w is not None for w in weights) and sum(weights) > 0
    shares = [(w / sum(weights)) if weighted else (1 / n if n else 0) for w in weights]

    def share(predicate):
        return sum(s for a, s in zip(assessments, shares) if predicate(a))

    return {
        "count": n,
        "weighted": weighted,
        "overall_counts": dict(Counter(a.overall for a in assessments)),
        "overall_share": {r: share(lambda a, r=r: a.overall == r) for r in ("GREEN", "AMBER", "RED", "NA")},
        "share_validated": share(lambda a: (a.sbti or {}).get("state") == "validated"),
        "share_committed": share(lambda a: (a.sbti or {}).get("state") == "committed"),
        "share_lapsed": share(lambda a: (a.sbti or {}).get("state") == "lapsed"),
        "share_no_sbti": share(lambda a: a.sbti_match.method not in ("ambiguous", "suggested") and (a.sbti is None or (a.sbti or {}).get("state") == "none")),
        "share_ambiguous": share(lambda a: a.sbti_match.method in ("ambiguous", "suggested")),
        "share_with_mq": share(lambda a: a.dimensions["governance"]["rag"] != "NA"),
        "share_with_cp": share(lambda a: a.dimensions["performance"]["rag"] != "NA"),
        "matched_sbti": sum(1 for a in assessments if a.sbti is not None),
        "matched_tpi": sum(1 for a in assessments if a.tpi is not None),
        "needs_check": sum(1 for a in assessments if a.sbti_match.needs_check or a.tpi_match.needs_check
                           or a.sbti_match.method == "suggested" or a.tpi_match.method == "suggested"),
    }
