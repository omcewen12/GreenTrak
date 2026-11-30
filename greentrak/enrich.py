"""Optional lookups that fill in missing identifiers before matching.

Two open services are used, and only to fill blanks, never to overwrite what the user supplied:

* GLEIF (api.gleif.org, no key needed): ISIN to LEI, plus the registration status of that LEI.
* OpenFIGI (api.openfigi.com): ISIN to a security name and ticker. A free API key raises the limits.

Only ISINs are looked up. Names are never searched, because a wrong guess would silently attach another
company's evidence. Every network problem is reported and skipped; nothing here raises to the caller.
"""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field, replace

from .matching import clean_isin

GLEIF_URL = "https://api.gleif.org/api/v1/lei-records"
FIGI_URL = "https://api.openfigi.com/v3/mapping"

FIGI_BATCH_NO_KEY = 10        # documented maximum jobs per request without a key
FIGI_BATCH_WITH_KEY = 100     # with a key
FIGI_GAP_NO_KEY = 2.5         # seconds between requests: 25 a minute is the documented limit
FIGI_GAP_WITH_KEY = 0.3
GLEIF_GAP = 0.4               # polite pacing; GLEIF publishes no per call fee
MAX_RETRIES = 2               # after a 429 or a temporary failure
RETRY_WAIT_CAP = 65           # seconds
ABORT_AFTER = 3               # consecutive failures before a service is given up for this run


def http_json(method, url, headers=None, payload=None, timeout=20):
    """Make one request. Returns (status, headers, parsed_json_or_None). Status 0 means no response at all."""
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    request = urllib.request.Request(url, data=data, method=method, headers=headers or {})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            raw = response.read()
            return response.status, dict(response.headers), _parse(raw)
    except urllib.error.HTTPError as error:
        try:
            raw = error.read()
        except Exception:
            raw = b""
        return error.code, dict(error.headers or {}), _parse(raw)
    except Exception:
        return 0, {}, None


def _parse(raw):
    try:
        return json.loads(raw.decode("utf-8")) if raw else None
    except Exception:
        return None


@dataclass
class EnrichReport:
    checked: int = 0              # distinct ISINs looked up
    skipped_no_isin: int = 0      # companies with no usable ISIN, left alone
    lei_added: int = 0
    lei_not_found: int = 0
    lei_lapsed: int = 0           # LEI found but not in an issued state
    names_added: int = 0
    tickers_added: int = 0
    figi_not_found: int = 0
    cache_hits: int = 0
    errors: list = field(default_factory=list)

    def to_dict(self) -> dict:
        return dict(self.__dict__)

    @property
    def added_anything(self) -> bool:
        return bool(self.lei_added or self.names_added or self.tickers_added)


# ------------------------------------------------------------------ GLEIF
def parse_gleif(body):
    """Pull the fields we need out of a GLEIF lei-records response. Returns None if there is no record."""
    if not isinstance(body, dict):
        return None
    records = body.get("data")
    if isinstance(records, dict):
        records = [records]
    if not records:
        return None
    record = records[0] or {}
    attributes = record.get("attributes") or {}
    entity = attributes.get("entity") or {}
    lei = str(record.get("id") or attributes.get("lei") or "").strip().upper()
    if not lei:
        return None
    return {
        "lei": lei,
        "legal_name": ((entity.get("legalName") or {}).get("name") or "").strip(),
        "country": ((entity.get("legalAddress") or {}).get("country") or "").strip(),
        "entity_status": str(entity.get("status") or ""),
        "registration_status": str((attributes.get("registration") or {}).get("status") or ""),
    }


def gleif_url(isin: str) -> str:
    query = urllib.parse.urlencode({"filter[isin]": isin, "page[size]": 1})
    return f"{GLEIF_URL}?{query}"


# ------------------------------------------------------------------ OpenFIGI
def parse_figi_job(job):
    """One element of the OpenFIGI response array. Returns a record, or None for a warning or an error."""
    if not isinstance(job, dict):
        return None
    data = job.get("data")
    if not data:
        return None
    first = data[0] or {}
    return {
        "name": str(first.get("name") or "").strip(),
        "ticker": str(first.get("ticker") or "").strip(),
        "exch_code": str(first.get("exchCode") or ""),
        "security_type": str(first.get("securityType") or ""),
        "composite_figi": str(first.get("compositeFIGI") or ""),
        "share_class_figi": str(first.get("shareClassFIGI") or ""),
    }


# ------------------------------------------------------------------ the driver
class _Service:
    """Tracks consecutive failures so a dead service is dropped for the run instead of retried for every company."""

    def __init__(self, label):
        self.label = label
        self.failures = 0
        self.dead = False

    def ok(self):
        self.failures = 0

    def fail(self, report, why):
        self.failures += 1
        if self.failures >= ABORT_AFTER and not self.dead:
            self.dead = True
            report.errors.append(f"{self.label} stopped after repeated failures ({why}). Remaining lookups were skipped.")


def _retry_wait(headers, sleep_default):
    for key, value in (headers or {}).items():
        if key.lower() == "retry-after":
            try:
                return min(float(value), RETRY_WAIT_CAP)
            except ValueError:
                break
    return sleep_default


def _call(http, sleep, service, report, method, url, headers, payload, label):
    """One request with a bounded retry on 429 and on no response. Returns (status, body) or (None, None)."""
    for attempt in range(MAX_RETRIES + 1):
        status, resp_headers, body = http(method, url, headers, payload)
        if status == 200:
            service.ok()
            return status, body
        if status == 429 or status == 0 or status >= 500:
            if attempt < MAX_RETRIES:
                sleep(_retry_wait(resp_headers, 5 * (attempt + 1)) if status == 429 else 2 * (attempt + 1))
                continue
            service.fail(report, "rate limited" if status == 429 else f"HTTP {status}" if status else "no response")
            return None, None
        if status == 404:
            service.ok()
            return status, None
        service.fail(report, f"HTTP {status}")
        if len(report.errors) < 5:
            report.errors.append(f"{label}: unexpected HTTP {status}.")
        return None, None
    return None, None


def enrich(entries, http=http_json, api_key="", use_gleif=True, use_figi=True, cache=None,
           sleep=time.sleep, progress=None, max_lookups=600):
    """Return (new_entries, report). Entries are copied, never changed in place.

    A blank field is filled only when a service returns a value. The `enrichment` dict on each entry records
    which field came from which service, so the origin of every identifier stays visible.
    """
    cache = cache if cache is not None else {}
    report = EnrichReport()
    lookups = {}
    for entry in entries:
        isin = clean_isin(entry.isin)
        if isin:
            lookups.setdefault(isin, None)
        else:
            report.skipped_no_isin += 1
    isins = list(lookups)[:max_lookups]
    if len(lookups) > max_lookups:
        report.errors.append(f"Only the first {max_lookups} ISINs were looked up. Run the list in parts for the rest.")
    report.checked = len(isins)
    needed_lei = {clean_isin(e.isin) for e in entries if clean_isin(e.isin) and not e.lei}
    needed_figi = {clean_isin(e.isin) for e in entries if clean_isin(e.isin) and (not e.name or not e.ticker)}

    gleif, figi = {}, {}
    total_steps = (len(needed_lei) if use_gleif else 0) + (len(needed_figi) if use_figi else 0)
    done = 0

    def tick():
        nonlocal done
        done += 1
        if progress and total_steps:
            progress(min(done / total_steps, 1.0))

    if use_gleif:
        service = _Service("GLEIF")
        for isin in isins:
            if isin not in needed_lei:
                continue
            key = ("gleif", isin)
            if key in cache:
                gleif[isin] = cache[key]
                report.cache_hits += 1
                tick()
                continue
            if service.dead:
                break
            status, body = _call(http, sleep, service, report, "GET", gleif_url(isin),
                                 {"Accept": "application/vnd.api+json"}, None, "GLEIF")
            if status == 200 or status == 404:
                cache[key] = gleif[isin] = parse_gleif(body)
            sleep(GLEIF_GAP)
            tick()

    if use_figi:
        service = _Service("OpenFIGI")
        batch_size = FIGI_BATCH_WITH_KEY if api_key else FIGI_BATCH_NO_KEY
        gap = FIGI_GAP_WITH_KEY if api_key else FIGI_GAP_NO_KEY
        headers = {"Content-Type": "application/json"}
        if api_key:
            headers["X-OPENFIGI-APIKEY"] = api_key
        pending = []
        for isin in isins:
            if isin not in needed_figi:
                continue
            key = ("figi", isin)
            if key in cache:
                figi[isin] = cache[key]
                report.cache_hits += 1
                tick()
            else:
                pending.append(isin)
        for start in range(0, len(pending), batch_size):
            if service.dead:
                break
            batch = pending[start:start + batch_size]
            jobs = [{"idType": "ID_ISIN", "idValue": isin} for isin in batch]
            status, body = _call(http, sleep, service, report, "POST", FIGI_URL, headers, jobs, "OpenFIGI")
            if status == 200 and isinstance(body, list) and len(body) == len(batch):
                for isin, job in zip(batch, body):
                    cache[("figi", isin)] = figi[isin] = parse_figi_job(job)
            elif status == 200:
                report.errors.append("OpenFIGI returned an unexpected response shape. That batch was skipped.")
            for _ in batch:
                tick()
            sleep(gap)

    out = []
    for entry in entries:
        isin = clean_isin(entry.isin)
        added = dict(entry.enrichment)
        updates = {}
        if isin and use_gleif and not entry.lei and isin in gleif:
            record = gleif[isin]
            if record:
                updates["lei"] = record["lei"]
                added["lei"] = "GLEIF" + (f" (registration {record['registration_status'].lower()})"
                                          if record["registration_status"] else "")
                report.lei_added += 1
                if record["registration_status"] and record["registration_status"].upper() != "ISSUED":
                    report.lei_lapsed += 1
            else:
                report.lei_not_found += 1
        if isin and use_figi and isin in figi:
            record = figi[isin]
            if record:
                if not entry.name and record["name"]:
                    updates["name"] = record["name"]
                    added["name"] = "OpenFIGI"
                    report.names_added += 1
                if not entry.ticker and record["ticker"]:
                    updates["ticker"] = record["ticker"]
                    added["ticker"] = "OpenFIGI"
                    report.tickers_added += 1
            else:
                report.figi_not_found += 1
        out.append(replace(entry, enrichment=added, **updates) if updates or added != entry.enrichment else entry)
    return out, report
