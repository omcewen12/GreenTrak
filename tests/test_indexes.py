import io

from greentrak.indexes import compare, list_name, lists_from_files
from greentrak.sbti import load_sbti
from greentrak.tpi import load_tpi

from . import fixtures


def sbti():
    return load_sbti(io.BytesIO(fixtures.sbti_xlsx()), "sbti.xlsx")


def test_list_names_come_from_file_names():
    assert list_name("FTSE_100-constituents.csv") == "FTSE 100 constituents"
    assert list_name("") == "list"


def test_bad_file_does_not_stop_the_others():
    good = fixtures.universe_csv()
    lists, problems = lists_from_files([("good.csv", good), ("bad.csv", b"Sector\nx\n"), ("good.csv", good)])
    assert set(lists) == {"good", "good 2"} and len(problems) == 1 and "bad.csv" in problems[0]


def test_compare_rows_and_shares():
    lists, _ = lists_from_files([("one.csv", fixtures.universe_csv())])
    rows = compare(lists, sbti(), None)
    row = rows[0]
    assert row["List"] == "one" and row["Companies"] == 6 and row["Weighted"]
    assert round(row["Validated target"], 2) == 0.5      # same figure the single-list run gives
    assert round(row["Validated or committed"], 2) == round(row["Validated target"] + row["Committed only"], 2)
    assert "TPI governance" not in row                   # no TPI file, no TPI columns


def test_compare_adds_tpi_columns_when_loaded():
    tpi = load_tpi([io.BytesIO(fixtures.tpi_mq_csv()), io.BytesIO(fixtures.tpi_cp_csv())], ["mq.csv", "cp.csv"])
    lists, _ = lists_from_files([("a.csv", fixtures.universe_csv()), ("b.csv", fixtures.universe_csv())])
    rows = compare(lists, sbti(), tpi)
    assert len(rows) == 2 and "TPI governance" in rows[0] and 0 <= rows[0]["TPI pathway"] <= 1
