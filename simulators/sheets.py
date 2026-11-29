"""Workbook schema and append-only Google Sheets transport."""

import json
import os
from hashlib import sha256
from time import sleep

import google.auth
import gspread
from gspread.exceptions import APIError

from .source_layout import CHOICES, LEDGER, TITLE, WORKSHEET_HEADERS

SCOPE = "https://www.googleapis.com/auth/spreadsheets"


def connect():
    spreadsheet_id = os.getenv("FINANCE_SHEET_ID")
    if not spreadsheet_id:
        raise ValueError("Set FINANCE_SHEET_ID to the private finance workbook's spreadsheet ID.")
    credentials, _ = google.auth.default(scopes=[SCOPE])
    client = gspread.authorize(credentials)
    client.set_timeout((10, 150))
    return client.open_by_key(spreadsheet_id)


def row_data(row):
    return {
        "values": [
            {} if value is None else {
                "userEnteredValue": {("stringValue" if isinstance(value, str) else "numberValue"): value},
            }
            for value in row
        ]
    }


def append_request(sheet_id, rows):
    return {
        "appendCells": {
            "sheetId": sheet_id,
            "rows": [row_data(row) for row in rows],
            "fields": "userEnteredValue",
        }
    }


def write_batch(book, requests):
    for attempt in range(7):
        try:
            return book.batch_update({"requests": requests})
        except APIError as error:
            if error.response.status_code != 429 or attempt == 6:
                raise
            sleep(2 ** attempt)


def read_sheet_ids(book):
    metadata = book.fetch_sheet_metadata(params={"fields": "properties(title),sheets(properties(sheetId,title))"})
    if metadata["properties"]["title"] != TITLE:
        raise ValueError(f"Use a dedicated private workbook named {TITLE!r}.")
    return {sheet["properties"]["title"]: sheet["properties"]["sheetId"] for sheet in metadata["sheets"]}


def verify_headers(book, sheet_ids):
    tabs = [tab for tab in WORKSHEET_HEADERS if tab in sheet_ids]
    if not tabs:
        return
    ranges = [f"'{tab}'!1:1" for tab in tabs]
    result = book.values_batch_get(ranges, params={"valueRenderOption": "UNFORMATTED_VALUE"})
    for tab, answer in zip(tabs, result["valueRanges"], strict=True):
        if answer.get("values") != [list(WORKSHEET_HEADERS[tab])]:
            raise ValueError(f"The existing {tab!r} tab has unexpected headers. Check the source contract.")


def setup(book):
    sheet_ids = read_sheet_ids(book)
    verify_headers(book, sheet_ids)
    missing = [tab for tab in WORKSHEET_HEADERS if tab not in sheet_ids]
    if not missing:
        return 0
    requests = [{"updateSpreadsheetProperties": {
        "properties": {"locale": "en_IN", "timeZone": "Asia/Kolkata"},
        "fields": "locale,timeZone",
    }}]
    # Explicit sheet IDs let each tab and header be created in one atomic request.
    available = (value for value in range(1, 2_147_483_647) if value not in sheet_ids.values())
    for tab in missing:
        sheet_id = next(available)
        header = WORKSHEET_HEADERS[tab]
        requests.extend([
            {"addSheet": {"properties": {
                "sheetId": sheet_id, "title": tab, "hidden": tab == LEDGER,
                "gridProperties": {"rowCount": 100, "columnCount": len(header), "frozenRowCount": 1},
            }}},
            append_request(sheet_id, [header]),
            {"addProtectedRange": {"protectedRange": {
                "range": {"sheetId": sheet_id, "startRowIndex": 0, "endRowIndex": 1},
                "description": "Finance source headers",
                "warningOnly": True,
            }}},
        ])
        for index, field in enumerate(header):
            if field not in CHOICES:
                continue
            requests.append({"setDataValidation": {
                "range": {"sheetId": sheet_id, "startRowIndex": 1, "startColumnIndex": index,
                          "endColumnIndex": index + 1},
                "rule": {
                    "condition": {
                        "type": "ONE_OF_LIST",
                        "values": [{"userEnteredValue": value} for value in CHOICES[field]],
                    },
                    "strict": True,
                    "showCustomUi": True,
                },
            }})
    write_batch(book, requests)
    return len(missing)


class SheetWriter:
    def __init__(self, book):
        self.book = book
        self.sheet_ids = read_sheet_ids(book)
        if set(WORKSHEET_HEADERS) - self.sheet_ids.keys():
            raise ValueError("Run the setup command before publishing data.")
        verify_headers(book, self.sheet_ids)
        rows = book.values_get(f"'{LEDGER}'!A2:B").get("values", [])
        self.published = {}
        for batch_id, fingerprint in rows:
            if batch_id in self.published:
                raise ValueError(f"Duplicate entry in simulation ledger: {batch_id}")
            self.published[batch_id] = fingerprint

    def publish(self, batch_id, tables, context=None):
        payload = json.dumps([context, tables], sort_keys=True, separators=(",", ":"))
        fingerprint = sha256(payload.encode()).hexdigest()
        if batch_id in self.published:
            if self.published[batch_id] != fingerprint:
                raise ValueError(f"Batch {batch_id} already exists with different generated data.")
            return False

        ledger_id = self.sheet_ids[LEDGER]
        lock_name = f"sim_{sha256(batch_id.encode()).hexdigest()[:32]}"
        requests = [
            append_request(self.sheet_ids[tab], rows)
            for tab, rows in tables.items() if rows
        ]
        requests.extend([
            append_request(ledger_id, [(batch_id, fingerprint)]),
            {"addNamedRange": {"namedRange": {
                "namedRangeId": lock_name,
                "name": lock_name,
                "range": {"sheetId": ledger_id, "startRowIndex": 0, "endRowIndex": 1,
                          "startColumnIndex": 0, "endColumnIndex": 1},
            }}},
        ])
        # A request that collides with an existing named range fails atomically.
        # After an ambiguous timeout, a fresh run reloads the ledger before retrying.
        write_batch(self.book, requests)
        self.published[batch_id] = fingerprint
        return True
