"""Reading the Environment Agency's spreadsheet, on a small copy of its layout."""

import pandas as pd
import pytest

from monitors import download

HEADERS = ["Unique ID", "Site Name", "Counted spills using 12-24h count method", "EDM Operation -\n% of reporting period EDM operational",
           "EDM Operation -\nReporting % -\nPrimary Reason <90%", "EDM Operation -\nAction taken / planned -\nStatus & timeframe"]


def test_revised_return_is_read_from_below_its_header_row():
    sheet = pd.DataFrame([["Title"] + [None] * 5, HEADERS, ["AWS1", "A", 3, 88.5, "Power", "Scheduled"], [None] * 6])
    table = download.tidy_revised_return(sheet)
    assert table.to_dict("records") == [{"UID": "AWS1", "countedSpills": 3, "edmOperationPercent": 88.5, "edmOperationReason": "Power", "edmOperationAction": "Scheduled"}]


def test_a_renamed_column_stops_the_download():
    sheet = pd.DataFrame([HEADERS[:3] + ["Something else"] + HEADERS[4:], ["AWS1", "A", 3, 88.5, None, None]])
    with pytest.raises(StopIteration):
        download.tidy_revised_return(sheet)
