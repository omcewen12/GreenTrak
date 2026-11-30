import io

import pytest

from greentrak.columns import DataFileError, read_table
from greentrak.sbti import classification, load_sbti, state_from_text
from greentrak.tpi import load_tpi, parse_alignment, parse_level

from . import fixtures


def test_sbti_header_found_below_title_block():
    data = load_sbti(io.BytesIO(fixtures.sbti_xlsx()), "sbti.xlsx")
    assert data.mapping["name"] == "Company Name"
    assert data.mapping["near_status"] == "Near term - Target Status"
    assert len(data.table) == 5  # six rows, one duplicate collapsed


def test_sbti_states_and_duplicate_keeps_strongest():
    table = load_sbti(io.BytesIO(fixtures.sbti_xlsx()), "sbti.xlsx").table.set_index("name")
    assert table.loc["Alpha Energy plc", "state"] == "validated"
    assert bool(table.loc["Alpha Energy plc", "net_zero_validated"])
    assert table.loc["Beta Foods Ltd", "state"] == "committed"
    assert table.loc["Gamma Mining Inc", "state"] == "lapsed"
    assert table.loc["Delta Retail SA", "state"] == "validated"
    assert table.loc["Delta Retail SA", "near_class"] == "WB2C"
    assert table.loc["Epsilon Chemicals AG", "near_class"] == "2C"


def test_sbti_warns_without_identifiers():
    csv = b"Company Name,Near term target status\nAlpha plc,Targets set\n"
    data = load_sbti(io.BytesIO(csv), "x.csv")
    assert any("name only" in w for w in data.warnings)


def test_sbti_missing_status_column_is_a_clear_error():
    with pytest.raises(DataFileError) as error:
        load_sbti(io.BytesIO(b"Company Name,Sector\nAlpha,Energy\n"), "x.csv")
    assert "status" in str(error.value).lower()
    assert "Sector" in str(error.value)  # lists what it did find


def test_unreadable_extension_rejected():
    with pytest.raises(DataFileError):
        read_table(io.BytesIO(b"x"), "data.pdf")


@pytest.mark.parametrize("text,expected", [
    ("Targets set", "validated"), ("Target set", "validated"), ("Committed", "committed"),
    ("Commitment removed", "lapsed"), ("Target expired", "lapsed"), ("No target", None), ("", None),
])
def test_state_from_text(text, expected):
    assert state_from_text(text) == expected


def test_classification():
    assert classification("1.5°C") == "1.5C"
    assert classification("Well-below 2°C") == "WB2C"
    assert classification("2°C") == "2C"
    assert classification("") == ""


@pytest.mark.parametrize("value,expected", [("Level 4", 4), (3.0, 3), ("4STAR", 4), ("", None), ("Level 9", None), (None, None)])
def test_parse_level(value, expected):
    assert parse_level(value) == expected


@pytest.mark.parametrize("value,expected", [
    ("1.5 Degrees", "1.5C"), ("Below 2 Degrees", "BELOW2"), ("Paris Pledges", "PARIS"),
    ("National Pledges", "NATIONAL"), ("Not Aligned", "NOT_ALIGNED"), ("No or unsuitable disclosure", "NO_DISCLOSURE"),
    ("", None),
])
def test_parse_alignment(value, expected):
    assert parse_alignment(value) == expected


def test_tpi_merges_governance_and_pathway_files():
    data = load_tpi([io.BytesIO(fixtures.tpi_mq_csv()), io.BytesIO(fixtures.tpi_cp_csv())], ["mq.csv", "cp.csv"])
    table = data.table.set_index("name_key")
    assert table.loc["alpha energy", "mq_level"] == 4
    assert table.loc["alpha energy", "cp_alignment"] == "1.5C"      # latest year wins
    assert table.loc["alpha energy", "cp_year"] == "2035"
    assert table.loc["zeta utilities", "cp_alignment"] == "NOT_ALIGNED"
    assert table.loc["gamma mining", "cp_alignment"] == "NO_DISCLOSURE"  # falls back to the year it has
    assert data.mq_count == 4 and data.cp_count == 3


def test_tpi_file_with_neither_dataset_is_rejected():
    with pytest.raises(DataFileError):
        load_tpi([io.BytesIO(b"Company Name,Sector\nAlpha,Energy\n")], ["x.csv"])


def test_combined_target_classes_use_the_weakest():
    from greentrak.sbti import classification
    assert classification("1.5°C/Well-below 2°C") == "WB2C"
    assert classification("Well-below 2°C/2°C") == "2C"
    assert classification("1.5°C/1.5°C") == "1.5C"
    assert classification("1.5°C") == "1.5C" and classification("") == ""


def test_one_column_csv_with_ampersands_and_hyphens_is_not_split():
    from greentrak.universe import from_file
    raw = b"Company\nCoca-Cola HBC\nIHG Hotels & Resorts\nM&G\nSmith & Nephew\n"
    entries = from_file(io.BytesIO(raw), "list.csv")
    assert [e.name for e in entries] == ["Coca-Cola HBC", "IHG Hotels & Resorts", "M&G", "Smith & Nephew"]


def test_ragged_csv_with_a_title_block_still_reads():
    from greentrak.universe import from_file
    raw = b"My index list\n\nCompany,ISIN,Weight\nAlpha plc,GB00AAAAAAA5,10\nBeta plc\n"
    entries = from_file(io.BytesIO(raw), "list.csv")
    assert [e.name for e in entries] == ["Alpha plc", "Beta plc"] and entries[0].weight == 10
