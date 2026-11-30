import io
import json

from greentrak.engine import run_assessment
from greentrak.report import LIMITATIONS, rows, to_json, to_markdown
from greentrak.sbti import load_sbti
from greentrak.tpi import load_tpi
from greentrak.universe import from_file

from . import fixtures


def build():
    sbti = load_sbti(io.BytesIO(fixtures.sbti_xlsx()), "sbti.xlsx")
    tpi = load_tpi([io.BytesIO(fixtures.tpi_mq_csv()), io.BytesIO(fixtures.tpi_cp_csv())], ["mq.csv", "cp.csv"])
    entries = from_file(io.BytesIO(fixtures.universe_csv()), "list.csv")
    return run_assessment(entries, sbti, tpi, claim_key="sbt")


def test_end_to_end_ratings():
    run = build()
    by_name = {a.entry.label: a for a in run["assessments"]}
    alpha = by_name["Alpha Energy plc"]
    assert alpha.sbti_match.method == "isin"
    assert alpha.dimensions["commitment"]["rag"] == "GREEN" and alpha.dimensions["governance"]["rag"] == "GREEN"
    assert by_name["Gamma Mining Inc"].dimensions["commitment"]["rag"] == "RED"     # removed target
    assert by_name["Omega Unknown Holdings"].sbti is None and by_name["Omega Unknown Holdings"].overall == "RED"
    assert by_name["Zeta Utilities"].dimensions["performance"]["rag"] == "RED"       # not aligned
    assert by_name["Beta Foods"].claim["verdict"] == "PARTLY"                         # committed only


def test_summary_uses_supplied_weights():
    summary = build()["summary"]
    assert summary["weighted"] and summary["count"] == 6
    assert round(summary["share_validated"], 2) == 0.5   # Alpha 40 + Delta 10 of 100


def test_outputs_are_complete_and_valid():
    run = build()
    table = rows(run["assessments"])
    assert len(table) == 6 and "Target commitment" in table[0] and "Claim verdict" in table[0]
    payload = json.loads(to_json(run))
    assert len(payload["companies"]) == 6 and payload["limitations"] == LIMITATIONS
    markdown = to_markdown(run)
    assert "# GreenTrak evidence working paper" in markdown and "Limitations" in markdown
    assert "Alpha Energy plc" in markdown


def test_runs_with_only_one_source_loaded():
    sbti = load_sbti(io.BytesIO(fixtures.sbti_xlsx()), "sbti.xlsx")
    entries = from_file(io.BytesIO(fixtures.universe_csv()), "list.csv")
    run = run_assessment(entries, sbti, None)
    assert all(a.tpi is None for a in run["assessments"])
    assert all(a.dimensions["governance"]["rag"] == "NA" for a in run["assessments"])


def _custom_sbti():
    import pandas as pd
    from greentrak.matching import name_key
    from greentrak.sbti import SbtiData
    names = ["Reckitt Benckiser Group plc", "Rio Tinto Citricos S.L."]
    table = pd.DataFrame({
        "name": names, "name_key": [name_key(n) for n in names], "isin": ["", ""], "lei": ["", ""],
        "country": ["UK", "Spain"], "sector": ["", ""], "state": ["validated", "lapsed"],
        "near_term_validated": [True, False], "net_zero_validated": [False, False],
        "near_status": ["", ""], "nz_status": ["", ""], "near_class": ["1.5C", ""], "near_year": ["", ""],
        "nz_year": ["", ""], "date": ["", ""], "target_withdrawn": [False, False], "status_reason": ["", ""],
    })
    return SbtiData(table, {}, [], 2, "", "x.xlsx")


def test_partial_match_is_only_a_suggestion_until_confirmed():
    from greentrak.universe import Entry
    entries = [Entry(name="Reckitt"), Entry(name="Rio Tinto")]
    before = run_assessment(entries, _custom_sbti(), None)
    a = before["assessments"][0]
    assert a.sbti is None and a.sbti_match.method == "suggested"          # evidence is NOT used
    assert a.dimensions["commitment"]["rag"] == "NA" and "confirming" in a.dimensions["commitment"]["reasons"][0]
    assert a.suggested["sbti"] == "Reckitt Benckiser Group plc"
    assert before["summary"]["needs_check"] == 2

    after = run_assessment(entries, _custom_sbti(), None, confirmed={("reckitt", "sbti")})
    b = after["assessments"][0]
    assert b.sbti_match.method == "name_confirmed" and b.sbti["state"] == "validated"
    assert after["assessments"][1].sbti is None                            # Rio Tinto stays unconfirmed: nothing leaks


def test_suggested_matches_are_listed_in_the_export():
    import json
    from greentrak.universe import Entry
    run = run_assessment([Entry(name="Reckitt")], _custom_sbti(), None)
    assert json.loads(to_json(run))["companies"][0]["suggested_matches"] == {"sbti": "Reckitt Benckiser Group plc"}
