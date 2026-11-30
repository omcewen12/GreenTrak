"""Matching a company in someone's list to a row in SBTi or TPI.

Identifiers come first because names are unreliable across markets. The order is ISIN, then
LEI, then an exact match on a cleaned name, then a cautious similarity match. A similarity
match is never silent: it is labelled so the person can confirm it.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from difflib import SequenceMatcher

from .columns import norm

LEGAL_WORDS = {
    "plc", "ltd", "limited", "inc", "incorporated", "corp", "corporation", "co", "company",
    "sa", "se", "ag", "nv", "n", "v", "spa", "s", "p", "a", "ab", "asa", "oyj", "kk", "llc", "lp",
    "bv", "gmbh", "kgaa", "sas", "aktiengesellschaft", "holding", "holdings", "the",
    "group", "groupe", "gruppe", "grp",
}
ISIN_RE = re.compile(r"^[A-Z]{2}[A-Z0-9]{9}[0-9]$")
FUZZY_THRESHOLD = 0.92
AMBIGUITY_MARGIN = 0.02


def clean_isin(value) -> str:
    text = re.sub(r"\s+", "", str(value or "")).upper()
    return text if ISIN_RE.match(text) else ""


def name_key(name) -> str:
    """A name reduced to its distinguishing words.

    No case, accents, punctuation, bracketed parts such as "(The)" or "(Group)", legal suffixes, the word
    "group", possessive s, or a leading initial ("J Sainsbury" and "Sainsbury's" both become "sainsbury").
    """
    text = re.sub(r"\([^)]*\)", " ", str(name or ""))
    text = norm(text.replace("&", " and "))
    words = [w for w in text.split() if w not in LEGAL_WORDS]
    words = [w for i, w in enumerate(words) if not (w == "s" and i > 0)]      # possessive s
    if len(words) > 1 and len(words[0]) == 1 and len(words[1]) >= 3 and words[1] != "and":
        words = words[1:]                                                   # leading initial
    return " ".join(words) if words else text


def unify_keys(table):
    """One key per company: its ISIN when known, and a name seen with an ISIN keeps that ISIN.

    Without this, the same company appearing once with an ISIN and once without would be
    treated as two companies. Names only merge within the same country when the table has
    one, because similar names in different countries are often different companies.
    """
    countries = table["country"] if "country" in table.columns else [""] * len(table)
    known = {}
    for isin, key, country in zip(table["isin"], table["name_key"], countries):
        if isin and key and (key, country) not in known:
            known[(key, country)] = isin
    return [isin or known.get((key, country), f"{key}|{country}")
            for isin, key, country in zip(table["isin"], table["name_key"], countries)]


@dataclass
class Match:
    row: int | None
    method: str      # isin, lei, name, name_fuzzy, name_partial, name_confirmed, suggested, ambiguous or none
    score: float = 1.0

    @property
    def found(self) -> bool:
        """True when the match may be used. A suggestion has a candidate row but is not used until confirmed."""
        return self.row is not None and self.method != "suggested"

    @property
    def needs_check(self) -> bool:
        return self.method in ("name_fuzzy", "name_partial", "name_confirmed")


class Matcher:
    """Index over a table that has name_key, isin and lei columns."""

    def __init__(self, table):
        self.table = table
        self.by_isin, self.by_lei, self.by_key = {}, {}, {}
        self.buckets: dict[str, list[int]] = {}
        self.by_first: dict[str, list[int]] = {}
        for i, row in enumerate(table.itertuples(index=False)):
            isin = clean_isin(getattr(row, "isin", ""))
            lei = str(getattr(row, "lei", "") or "").strip().upper()
            key = str(getattr(row, "name_key", "") or "")
            if isin:
                self.by_isin.setdefault(isin, i)
            if lei:
                self.by_lei.setdefault(lei, i)
            if key:
                self.by_key.setdefault(key, []).append(i)
                self.buckets.setdefault(key.split()[0][:4], []).append(i)
                self.by_first.setdefault(key.split()[0], []).append(i)
        self.keys = list(table["name_key"]) if len(table) else []

    def match(self, name="", isin="", lei="") -> Match:
        isin = clean_isin(isin)
        if isin and isin in self.by_isin:
            return Match(self.by_isin[isin], "isin")
        lei = str(lei or "").strip().upper()
        if lei and lei in self.by_lei:
            return Match(self.by_lei[lei], "lei")
        key = name_key(name)
        if not key:
            return Match(None, "none", 0.0)
        if key in self.by_key:
            rows = self.by_key[key]
            if len(rows) > 1:
                return Match(None, "ambiguous", 1.0)   # several companies share this name: do not guess
            return Match(rows[0], "name")
        scored = []
        for i in self.buckets.get(key.split()[0][:4], []):
            candidate = self.keys[i]
            score = SequenceMatcher(None, key, candidate).ratio()
            if score >= FUZZY_THRESHOLD:
                scored.append((score, i))
        if not scored:
            return self._partial(key)
        scored.sort(reverse=True)
        if len(scored) > 1 and scored[0][0] - scored[1][0] < AMBIGUITY_MARGIN:
            return Match(None, "ambiguous", scored[0][0])
        return Match(scored[0][1], "name_fuzzy", round(scored[0][0], 3))

    def _partial(self, key) -> Match:
        """One name is the start of the other, as in "Reckitt" and "Reckitt Benckiser". Deliberately narrow:
        the shorter name must be distinctive, at most two words may be added, and only one company may fit."""
        words = key.split()
        found = {}
        for i in self.by_first.get(words[0], []):
            other = self.keys[i].split()
            short, long_ = (words, other) if len(words) <= len(other) else (other, words)
            if long_[:len(short)] != short or len(long_) - len(short) > 2 or len(long_) == len(short):
                continue
            if short is words and len("".join(short)) < 6:
                continue                         # a short list name must be distinctive, e.g. not "Next"
            if short is other and (len(short) < 2 or len("".join(short)) < 8):
                continue                         # a short row in the evidence file must be specific too
            found[i] = round(len("".join(short)) / len("".join(long_)), 3)
        if len(found) == 1:
            row, score = next(iter(found.items()))
            return Match(row, "name_partial", score)
        if len(found) > 1:
            return Match(None, "ambiguous", 0.9)
        return Match(None, "none", 0.0)
