import csv
import io

import pytest

from app.services.csv_io import csv_record, safe_text


@pytest.mark.parametrize(
    "value",
    ["=SUM(1,2)", "+cmd", "-opaque", "@cmd", "  \t=cmd", "\u2003=cmd", " \x01=cmd", "\n=cmd"],
)
def test_spreadsheet_formula_text_is_neutralized(value):
    exported = csv_record([1, safe_text(value), -2.5, 0.125, safe_text("v1")])
    row = next(csv.reader(io.StringIO(exported)))
    assert row[1] == "'" + value
    assert row[0] == "1" and row[2] == "-2.5" and row[3] == "0.125"
