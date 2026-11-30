from greentrak.enrich import (ABORT_AFTER, FIGI_URL, GLEIF_URL, enrich, parse_figi_job, parse_gleif)
from greentrak.universe import Entry

SHELL = "GB00BP6MXD84"
UNILEVER = "GB00B10RZP78"


def gleif_body(lei="21380068P1DX3RMW8C62", status="ISSUED"):
    return {"data": [{"id": lei, "attributes": {"entity": {"legalName": {"name": "Shell plc"},
            "legalAddress": {"country": "GB"}, "status": "ACTIVE"}, "registration": {"status": status}}}]}


class FakeNet:
    """Stands in for the internet. Records every call so tests can check batching, headers and pacing."""

    def __init__(self, gleif=None, figi=None, gleif_status=200, figi_status=200):
        self.gleif = gleif or {}
        self.figi = figi or {}
        self.gleif_status, self.figi_status = gleif_status, figi_status
        self.calls = []
        self.sleeps = []

    def http(self, method, url, headers=None, payload=None):
        self.calls.append((method, url, headers, payload))
        if url.startswith(GLEIF_URL):
            if self.gleif_status != 200:
                return self.gleif_status, {}, None
            isin = url.split("filter%5Bisin%5D=")[1].split("&")[0]
            return 200, {}, self.gleif.get(isin, {"data": []})
        assert url == FIGI_URL and method == "POST"
        if self.figi_status != 200:
            return self.figi_status, {"Retry-After": "7"}, None
        out = []
        for job in payload:
            hit = self.figi.get(job["idValue"])
            out.append({"data": [hit]} if hit else {"warning": "No identifier found."})
        return 200, {}, out

    def sleep(self, seconds):
        self.sleeps.append(seconds)


def run(entries, net, **kw):
    return enrich(entries, http=net.http, sleep=net.sleep, **kw)


def test_parsers_tolerate_odd_shapes():
    assert parse_gleif(None) is None and parse_gleif({"data": []}) is None and parse_gleif("x") is None
    assert parse_gleif(gleif_body())["lei"] == "21380068P1DX3RMW8C62"
    assert parse_figi_job({"warning": "No identifier found."}) is None and parse_figi_job(None) is None
    assert parse_figi_job({"data": [{"name": "SHELL PLC", "ticker": "SHEL"}]})["ticker"] == "SHEL"


def test_fills_blanks_and_labels_the_source():
    net = FakeNet(gleif={SHELL: gleif_body()}, figi={SHELL: {"name": "SHELL PLC", "ticker": "SHEL"}})
    out, report = run([Entry(isin=SHELL, weight=5)], net)
    e = out[0]
    assert e.lei == "21380068P1DX3RMW8C62" and e.name == "SHELL PLC" and e.ticker == "SHEL" and e.weight == 5
    assert e.enrichment["lei"].startswith("GLEIF") and e.enrichment["name"] == "OpenFIGI"
    assert (report.lei_added, report.names_added, report.tickers_added) == (1, 1, 1)


def test_never_overwrites_what_the_user_supplied():
    net = FakeNet(gleif={SHELL: gleif_body()}, figi={SHELL: {"name": "SHELL PLC", "ticker": "SHEL"}})
    mine = Entry(name="Shell (mine)", isin=SHELL, lei="MYLEI", ticker="XX")
    out, report = run([mine], net)
    assert (out[0].name, out[0].lei, out[0].ticker) == ("Shell (mine)", "MYLEI", "XX")
    assert out[0].enrichment == {} and not report.added_anything
    assert not any(c[1].startswith(GLEIF_URL) for c in net.calls)   # nothing to fetch, so no GLEIF call


def test_inputs_are_not_mutated_and_no_isin_is_skipped():
    original = Entry(isin=SHELL)
    out, report = run([original, Entry(name="Name only")], FakeNet(gleif={SHELL: gleif_body()}))
    assert original.lei == "" and out[0].lei != ""
    assert out[1].name == "Name only" and report.skipped_no_isin == 1 and report.checked == 1


def test_not_found_is_counted_not_guessed():
    out, report = run([Entry(isin=UNILEVER)], FakeNet())
    assert out[0].lei == "" and report.lei_not_found == 1 and report.figi_not_found == 1


def test_lapsed_lei_is_flagged():
    out, report = run([Entry(isin=SHELL)], FakeNet(gleif={SHELL: gleif_body(status="LAPSED")}))
    assert report.lei_lapsed == 1 and "lapsed" in out[0].enrichment["lei"]


def test_openfigi_batches_and_key_header():
    isins = [f"GB00B{i:07d}"[:12] for i in range(25)]
    entries = [Entry(isin=i) for i in isins]
    net = FakeNet()
    run(entries, net, use_gleif=False)
    posts = [c for c in net.calls if c[0] == "POST"]
    assert [len(c[3]) for c in posts] == [10, 10, 5]
    assert all("X-OPENFIGI-APIKEY" not in c[2] for c in posts)
    assert posts[0][3][0] == {"idType": "ID_ISIN", "idValue": isins[0]}
    keyed = FakeNet()
    run(entries, keyed, use_gleif=False, api_key="abc")
    posts = [c for c in keyed.calls if c[0] == "POST"]
    assert [len(c[3]) for c in posts] == [25] and posts[0][2]["X-OPENFIGI-APIKEY"] == "abc"


def test_rate_limit_is_respected_and_retried():
    net = FakeNet(figi_status=429)
    out, report = run([Entry(isin=SHELL)], net, use_gleif=False)
    assert 7 in net.sleeps                       # waited as long as Retry-After said
    assert len([c for c in net.calls if c[0] == "POST"]) == 3   # first try plus two retries, then stops
    assert out[0].name == "" and report.errors == []   # a single failure is not yet "stopped"


def test_a_dead_service_is_dropped_and_reported_once():
    entries = [Entry(isin=f"GB00B{i:07d}"[:12]) for i in range(ABORT_AFTER + 4)]
    net = FakeNet(gleif_status=0)
    out, report = run(entries, net, use_figi=False)
    assert any("GLEIF stopped" in e for e in report.errors) and len(report.errors) == 1
    assert len([c for c in net.calls if c[1].startswith(GLEIF_URL)]) < len(entries) * 3


def test_cache_prevents_repeat_requests():
    cache = {}
    net = FakeNet(gleif={SHELL: gleif_body()}, figi={SHELL: {"name": "SHELL PLC", "ticker": "SHEL"}})
    run([Entry(isin=SHELL)], net, cache=cache)
    first = len(net.calls)
    out, report = run([Entry(isin=SHELL)], net, cache=cache)
    assert len(net.calls) == first and report.cache_hits == 2 and out[0].lei


def test_lookup_cap_is_reported():
    entries = [Entry(isin=f"GB00B{i:07d}"[:12]) for i in range(5)]
    _, report = run(entries, FakeNet(), max_lookups=2)
    assert report.checked == 2 and any("first 2 ISINs" in e for e in report.errors)


def test_enriched_lei_enables_an_identifier_match():
    import pandas as pd
    from greentrak.matching import Matcher, name_key
    table = pd.DataFrame([{"name": "Shell plc", "name_key": name_key("Shell plc"), "isin": "", "lei": "21380068P1DX3RMW8C62"}])
    matcher = Matcher(table)
    before = Entry(isin=SHELL)
    assert not matcher.match(before.name, before.isin, before.lei).found      # ISIN only: SBTi row has no ISIN
    out, _ = run([before], FakeNet(gleif={SHELL: gleif_body()}), use_figi=False)
    hit = matcher.match(out[0].name, out[0].isin, out[0].lei)
    assert hit.found and hit.method == "lei"
