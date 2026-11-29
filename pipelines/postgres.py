"""Publish an approved set of changes to PostgreSQL in one transaction."""

import json

from psycopg2 import sql
from psycopg2.extras import Json, execute_values

from simulators.source_layout import HEADERS

from .validation import KEYS, key_of

LOCK_ID = 83021738


def json_value(value):
    return Json(value, dumps=lambda data: json.dumps(data, default=str))


def identifiers(names):
    return sql.SQL(", ").join(map(sql.Identifier, names))


def table_name(tab):
    return sql.Identifier("finance", tab)


def begin_run(connection, source_id):
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_try_advisory_lock(%s)", (LOCK_ID,))
        if not cursor.fetchone()[0]:
            raise ValueError("A finance pipeline run is already active.")
        cursor.execute("SELECT source_id FROM pipeline.source_binding")
        bound = cursor.fetchone()
        if bound and bound[0] != source_id:
            raise ValueError("The database is already bound to a different finance workbook.")
        cursor.execute("""
            UPDATE pipeline.runs
            SET status = 'INTERRUPTED', finished_at = clock_timestamp(),
                detail = '{"error": "Previous database session ended before publication"}'
            WHERE status = 'RUNNING'
        """)
        cursor.execute("INSERT INTO pipeline.runs DEFAULT VALUES RETURNING run_id")
        run_id = cursor.fetchone()[0]
    connection.commit()
    return run_id


def read_previous(connection):
    with connection.cursor() as cursor:
        current = {}
        for tab, columns in HEADERS.items():
            cursor.execute(sql.SQL("SELECT {} FROM {}").format(identifiers(columns), table_name(tab)))
            current[tab] = {key_of(tab, record): record for record in cursor}
        cursor.execute("SELECT worksheet, source_key FROM pipeline.missing_candidates")
        pending = {(tab, tuple(key)) for tab, key in cursor}
    connection.commit()
    return current, pending


def delete_rows(cursor, tab, keys):
    if keys:
        statement = sql.SQL("DELETE FROM {} WHERE ({}) IN (VALUES %s)").format(
            table_name(tab), identifiers(KEYS[tab]),
        )
        # Explicit casts keep the composite budget date typed in a VALUES list.
        template = "(%s::date, %s, %s, %s)" if tab == "monthly_budgets" else None
        execute_values(cursor, statement, keys, template=template, page_size=500)


def upsert_rows(cursor, tab, rows):
    if rows:
        columns = HEADERS[tab]
        changes = sql.SQL(", ").join(
            sql.SQL("{0} = EXCLUDED.{0}").format(sql.Identifier(name))
            for name in columns if name not in KEYS[tab]
        )
        statement = sql.SQL("INSERT INTO {} ({}) VALUES %s ON CONFLICT ({}) DO UPDATE SET {}").format(
            table_name(tab), identifiers(columns), identifiers(KEYS[tab]), changes,
        )
        execute_values(cursor, statement, list(rows.values()), page_size=500)


def finish(connection, run_id, status, detail):
    with connection.cursor() as cursor:
        cursor.execute("""
            UPDATE pipeline.runs SET status = %s, detail = %s, finished_at = clock_timestamp()
            WHERE run_id = %s
        """, (status, json_value(detail), run_id))


def publish(connection, run_id, source_id, publication):
    with connection.cursor() as cursor:
        cursor.execute("SET CONSTRAINTS ALL DEFERRED")
        targets = "financial_targets"
        delete_rows(cursor, targets, list(publication.writes[targets]) + publication.deletes[targets])
        for tab in HEADERS:
            upsert_rows(cursor, tab, publication.writes[tab])
        for tab in reversed(HEADERS):
            if tab != targets:
                delete_rows(cursor, tab, publication.deletes[tab])

        cursor.execute("DELETE FROM pipeline.missing_candidates")
        execute_values(cursor, "INSERT INTO pipeline.missing_candidates VALUES %s",
                       [(tab, json_value(key)) for tab, key in publication.pending], page_size=500)
        execute_values(
            cursor,
            """INSERT INTO pipeline.rejections
                (run_id, worksheet, sheet_row, source_key, code, description, source_values)
                VALUES %s""",
            [(run_id, error.tab, error.row, json_value(error.key) if error.key is not None else None,
              error.code, error.reason, json_value(error.values) if error.values is not None else None)
             for error in publication.rejects],
            page_size=500,
        )
        cursor.execute("INSERT INTO pipeline.source_binding (source_id) VALUES (%s) ON CONFLICT DO NOTHING", (source_id,))
    finish(connection, run_id, "SUCCEEDED", publication.summary)
    connection.commit()
