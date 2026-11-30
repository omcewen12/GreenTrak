import io

import pytest

from greentrak.columns import DataFileError
from greentrak.universe import from_file, from_text, parse_weight

from . import fixtures


def test_file_with_weights_and_isins():
    entries = from_file(io.BytesIO(fixtures.universe_csv()), "list.csv")
    assert len(entries) == 6
    assert entries[0].name == "Alpha Energy plc" and entries[0].isin == "GB00AAAAAAA5" and entries[0].weight == 40


def test_pasted_text_names_isins_and_weights():
    entries = from_text("Shell plc, 8.4\nGB00B03MLX29\n\nUnilever\n")
    assert [e.label for e in entries] == ["Shell plc", "GB00B03MLX29", "Unilever"]
    assert entries[0].weight == 8.4 and entries[1].isin == "GB00B03MLX29" and entries[1].name == ""


def test_empty_inputs_are_clear_errors():
    with pytest.raises(DataFileError):
        from_text("  \n ")
    with pytest.raises(DataFileError):
        from_file(io.BytesIO(b"Company Name,Sector\n,\n"), "x.csv")


def test_parse_weight():
    assert parse_weight("12.5%") == 12.5 and parse_weight("1,000") == 1000
    assert parse_weight("") is None and parse_weight("abc") is None and parse_weight("-3") is None
