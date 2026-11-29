"""Read the finance workbook in bounded, checked pages."""

import os
from itertools import islice

import google.auth
import gspread

from simulators.source_layout import HEADERS, TITLE

SHEETS_READONLY = "https://www.googleapis.com/auth/spreadsheets.readonly"


def open_source():
    sheet_id = os.getenv("FINANCE_SHEET_ID")
    if not sheet_id:
        raise ValueError("Set FINANCE_SHEET_ID for the verified full-history workbook.")
    credentials_file = os.getenv("FINANCE_ETL_GOOGLE_CREDENTIALS")
    if credentials_file:
        credentials, _ = google.auth.load_credentials_from_file(credentials_file, scopes=[SHEETS_READONLY])
    else:
        credentials, _ = google.auth.default(scopes=[SHEETS_READONLY])
    client = gspread.authorize(credentials)
    client.set_timeout((10, 120))
    return client.open_by_key(sheet_id)


def layout(book):
    response = book.fetch_sheet_metadata(params={
        "fields": "properties(title),sheets(properties(title,sheetId,gridProperties(rowCount,columnCount)))",
    })
    if response["properties"]["title"] != TITLE:
        raise ValueError("The configured spreadsheet is not the finance source workbook.")
    grids = {
        sheet["properties"]["title"]: sheet["properties"]
        for sheet in response["sheets"]
    }
    missing = HEADERS.keys() - grids.keys()
    if missing:
        raise ValueError(f"Required source tabs are missing: {', '.join(sorted(missing))}")
    return {
        tab: (grids[tab]["sheetId"], grids[tab]["gridProperties"]["rowCount"],
              grids[tab]["gridProperties"]["columnCount"])
        for tab in HEADERS
    }


def batches(iterator, size):
    while page := list(islice(iterator, size)):
        yield page


def extract(book):
    initial_layout = layout(book)
    records = {tab: [] for tab in HEADERS}
    headers = book.values_batch_get(
        [f"'{tab}'!1:1" for tab in HEADERS], params={"valueRenderOption": "FORMULA"},
    )["valueRanges"]
    for (tab, fields), result in zip(HEADERS.items(), headers, strict=True):
        if result.get("values") != [list(fields)]:
            raise ValueError(f"Source headers changed in {tab}.")
    pages = (
        (tab, first, min(first + 1999, row_count))
        for tab, (_, row_count, _) in initial_layout.items()
        for first in range(2, row_count + 1, 2000)
    )
    for window in batches(pages, 3):
        ranges = [f"'{tab}'!{first}:{last}" for tab, first, last in window]
        returned = book.values_batch_get(ranges, params={
            "valueRenderOption": "FORMULA", "dateTimeRenderOption": "SERIAL_NUMBER",
        })["valueRanges"]
        for (tab, first, last), result in zip(window, returned, strict=True):
            rows = result.get("values", [])
            if len(rows) > last - first + 1:
                raise ValueError(f"Unexpected page length in {tab}.")
            records[tab].extend((index, row) for index, row in enumerate(rows, start=first)
                                if any(value not in ("", None) for value in row))
    if initial_layout != layout(book):
        raise ValueError("Workbook layout changed during extraction. Retry after the source is stable.")
    return records
