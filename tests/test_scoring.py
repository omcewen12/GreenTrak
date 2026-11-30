from greentrak.matching import Match
from greentrak.scoring import CLAIMS, assess, evaluate_claim, summarise
from greentrak.universe import Entry

HIT = Match(0, "isin")
MISS = Match(None, "none", 0.0)


def sbti(state="validated", cls="1.5C", nz=False):
    return {"state": state, "near_class": cls, "net_zero_validated": nz}


def tpi(mq=4, cp="1.5C", year="2035"):
    return {"mq_level": mq, "cp_alignment": cp, "cp_year": year}


def run(s, t, claim=None, weight=None):
    return assess(Entry(name="Co", weight=weight), s, t, HIT if s else MISS, HIT if t else MISS, claim)


def test_best_case_is_green_everywhere():
    a = run(sbti(nz=True), tpi())
    assert a.overall == "GREEN"
    assert all(d["rag"] == "GREEN" for d in a.dimensions.values())


def test_overall_is_the_worst_rated_dimension():
    a = run(sbti(), tpi(mq=1))
    assert a.dimensions["governance"]["rag"] == "RED"
    assert a.overall == "RED" and a.overall_reasons == ["Climate governance"]


def test_missing_data_is_never_green():
    a = run(None, None)
    assert a.dimensions["governance"]["rag"] == "NA" and a.dimensions["performance"]["rag"] == "NA"
    assert a.dimensions["commitment"]["rag"] == "AMBER"
    assert a.dimensions["coverage"]["rag"] == "RED"
    assert a.overall == "RED"


def test_coverage_levels():
    two = run(sbti(), tpi(cp=""))
    assert two.dimensions["coverage"]["rag"] == "AMBER"
    assert "no TPI Carbon Performance" in two.dimensions["coverage"]["reasons"][0]
    one = run(sbti(), None)
    assert one.dimensions["coverage"]["rag"] == "RED"


def test_commitment_rules():
    assert run(sbti("committed", ""), None).dimensions["commitment"]["rag"] == "AMBER"
    assert run(sbti("lapsed", ""), None).dimensions["commitment"]["rag"] == "RED"
    assert run(sbti("validated", "2C"), None).dimensions["commitment"]["rag"] == "AMBER"
    assert run(sbti("validated", ""), None).dimensions["commitment"]["rag"] == "GREEN"  # class not in file: no downgrade


def test_governance_thresholds():
    assert run(None, tpi(mq=4)).dimensions["governance"]["rag"] == "GREEN"
    assert run(None, tpi(mq=3)).dimensions["governance"]["rag"] == "AMBER"
    assert run(None, tpi(mq=2)).dimensions["governance"]["rag"] == "RED"
    assert run(None, tpi(mq=float("nan"))).dimensions["governance"]["rag"] == "NA"


def test_pathway_ratings():
    for value, rag in [("1.5C", "GREEN"), ("BELOW2", "GREEN"), ("PARIS", "AMBER"), ("NATIONAL", "AMBER"),
                       ("NO_DISCLOSURE", "AMBER"), ("NOT_ALIGNED", "RED"), ("", "NA")]:
        assert run(None, tpi(cp=value)).dimensions["performance"]["rag"] == rag, value


def test_claim_verdicts():
    assert evaluate_claim("sbt", sbti(), None)["verdict"] == "SUPPORTED"
    assert evaluate_claim("sbt", sbti("committed"), None)["verdict"] == "PARTLY"
    assert evaluate_claim("sbt", None, None)["verdict"] == "CONTRADICTED"
    assert evaluate_claim("netzero", sbti(), None)["verdict"] == "PARTLY"
    assert evaluate_claim("netzero", sbti(nz=True), None)["verdict"] == "SUPPORTED"
    assert evaluate_claim("paris", None, tpi(cp="NOT_ALIGNED"))["verdict"] == "CONTRADICTED"
    assert evaluate_claim("paris", None, None)["verdict"] == "UNTESTABLE"
    assert evaluate_claim("paris", sbti(cls="1.5C"), None)["verdict"] == "PARTLY"  # no benchmark, but target class says 1.5
    assert evaluate_claim("governance", None, tpi(mq=5))["verdict"] == "SUPPORTED"
    assert evaluate_claim("governance", None, None)["verdict"] == "UNTESTABLE"
    assert set(CLAIMS) == {"sbt", "netzero", "paris", "governance"}


def test_fuzzy_and_ambiguous_matches_leave_a_note():
    a = assess(Entry(name="Co"), sbti(), None, Match(0, "name_fuzzy", 0.95), Match(None, "ambiguous", 0.93))
    assert any("Confirm" in n for n in a.notes) and any("more than one similar name" in n for n in a.notes)


def test_summary_weighted_and_equal():
    items = [run(sbti(), tpi(), weight=75), run(None, None, weight=25)]
    weighted = summarise(items, use_weights=True)
    assert weighted["weighted"] and round(weighted["share_validated"], 2) == 0.75
    equal = summarise(items, use_weights=False)
    assert not equal["weighted"] and equal["share_validated"] == 0.5
    mixed = summarise([run(sbti(), tpi(), weight=75), run(None, None, weight=None)], use_weights=True)
    assert not mixed["weighted"]  # a missing weight means we do not pretend to weight


def test_unloaded_source_is_not_rated_rather_than_red():
    a = assess(Entry(name="Co"), sbti(), None, HIT, MISS, None, sbti_loaded=True, tpi_loaded=False)
    assert a.dimensions["governance"]["rag"] == "NA" and a.dimensions["coverage"]["rag"] == "NA"
    assert a.dimensions["commitment"]["rag"] == "GREEN"
    assert a.overall == "AMBER"   # one rated dimension is not enough for green


def test_ambiguous_name_is_not_a_failure_and_claims_are_untestable():
    amb = Match(None, "ambiguous", 1.0)
    a = assess(Entry(name="Colas"), None, None, amb, amb, "sbt")
    assert a.dimensions["commitment"]["rag"] == "NA" and a.overall == "NA"
    assert a.claim["verdict"] == "UNTESTABLE" and "ISIN" in a.claim["detail"]


def test_claim_untestable_when_its_file_is_missing():
    a = assess(Entry(name="Co"), None, None, MISS, MISS, "governance", sbti_loaded=True, tpi_loaded=False)
    assert a.claim["verdict"] == "UNTESTABLE"
