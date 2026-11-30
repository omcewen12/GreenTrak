import pandas as pd

from greentrak.matching import Matcher, clean_isin, name_key


def table():
    return pd.DataFrame({
        "name_key": [name_key(n) for n in ["Alpha Energy plc", "Beta Foods Ltd", "Gamma Holdings Group", "Gamma Holdings Grup"]],
        "isin": ["GB00AAAAAAA5", "", "", ""],
        "lei": ["", "LEI123", "", ""],
    })


def test_name_key_strips_legal_words_and_punctuation():
    assert name_key("Alpha Energy PLC") == "alpha energy"
    assert name_key("L'Oréal S.A.") == "oreal"      # a leading initial is dropped on both sides, so they still agree
    assert name_key("AT&T Inc.") == "at and t"
    assert name_key("The Beta Foods Limited") == "beta foods"


def test_isin_beats_a_wrong_name():
    m = Matcher(table()).match(name="Completely Different", isin="gb00aaaaaaa5")
    assert (m.row, m.method) == (0, "isin")


def test_lei_and_exact_name():
    matcher = Matcher(table())
    assert matcher.match(lei="lei123").method == "lei"
    assert matcher.match(name="BETA FOODS").method == "name"


def test_fuzzy_match_is_labelled_for_confirmation():
    frame = pd.DataFrame({"name_key": ["northern energy partners"], "isin": [""], "lei": [""]})
    m = Matcher(frame).match(name="Northern Energy Partner")
    assert m.method == "name_fuzzy" and m.needs_check and m.score >= 0.92


def test_two_close_candidates_are_ambiguous_not_guessed():
    frame = pd.DataFrame({"name_key": ["northern energy partners", "northern energy partnerz"],
                          "isin": ["", ""], "lei": ["", ""]})
    m = Matcher(frame).match(name="Northern Energy Partnerx")
    assert m.row is None and m.method == "ambiguous"


def test_no_match_and_bad_isin():
    assert Matcher(table()).match(name="Unknown Corp").method == "none"
    assert clean_isin("not an isin") == ""
    assert clean_isin("gb00 aaaaaaa5") == "GB00AAAAAAA5"


def test_same_name_in_two_countries_stays_two_companies_and_is_ambiguous():
    import pandas as pd
    from greentrak.matching import Matcher, name_key, unify_keys
    table = pd.DataFrame([
        {"name": "COLAS Ltd", "isin": "", "lei": "", "country": "United Kingdom"},
        {"name": "COLAS SA", "isin": "FR0000121634", "lei": "", "country": "France"},
    ])
    table["name_key"] = table["name"].map(name_key)
    assert len(set(unify_keys(table))) == 2                      # not merged across countries
    assert Matcher(table).match("Colas").method == "ambiguous"    # a bare name cannot choose
    assert Matcher(table).match("Colas", isin="FR0000121634").method == "isin"


def test_name_key_handles_real_world_variants():
    assert name_key("National Grid (Group) PLC") == name_key("National Grid plc") == "national grid"
    assert name_key("Weir Group PLC (The)") == name_key("Weir") == "weir"
    assert name_key("J Sainsbury plc") == name_key("Sainsbury's") == "sainsbury"
    assert name_key("British American Tobacco (BAT)") == name_key("British American Tobacco")
    assert name_key("M&G") == "m and g"                       # a real name made of single letters is not mangled
    assert name_key("3i Group plc") == name_key("3i") == "3i"


def _m(keys):
    return Matcher(pd.DataFrame({"name_key": keys, "isin": [""] * len(keys), "lei": [""] * len(keys)}))


def test_partial_match_finds_the_short_form_but_is_labelled():
    m = _m(["reckitt benckiser", "unrelated co"]).match("Reckitt")
    assert (m.row, m.method) == (0, "name_partial") and m.needs_check


def test_partial_match_is_narrow():
    assert _m(["next level"]).match("Next").method == "none"                         # too short to be distinctive
    assert _m(["rentokil"]).match("Rentokil Initial").method == "none"               # a one word row is too vague
    assert _m(["reckitt benckiser", "reckitt holdings uk"]).match("Reckitt").method == "ambiguous"
    assert _m(["alpha beta gamma delta epsilon"]).match("Alpha Beta").method == "none"   # more than two words added


def test_fuzzy_matches_a_one_letter_spelling_difference_in_the_first_word():
    m = _m(["howden joinery"]).match("Howdens Joinery")
    assert m.method == "name_fuzzy" and m.row == 0
