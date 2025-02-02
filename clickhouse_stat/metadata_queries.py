"""Queries against ClickHouse system tables.

Only metadata tables such as ``system.tables`` and ``system.parts`` are used
here. Business data itself is never scanned.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

from .client import ClickHouseClient


@dataclass
class TableOverview:
    """High-level information about a single ClickHouse table."""

    database: str
    table: str
    engine: str
    uuid: str | None
    comment: str | None
    rows: int | None
    bytes_on_disk: int | None


def get_table_overview(
    client: ClickHouseClient,
    *,
    database: str,
    table: str,
) -> TableOverview:
    """Return a :class:`TableOverview` with basic information about a table."""

    sql = """
    SELECT
        t.database,
        t.name AS table,
        t.engine,
        toString(t.uuid) AS uuid,
        t.comment,
        p.rows AS rows,
        p.bytes_on_disk AS bytes_on_disk
    FROM system.tables AS t
    LEFT JOIN (
        SELECT
            database,
            table,
            sum(rows) AS rows,
            sum(bytes_on_disk) AS bytes_on_disk
        FROM system.parts
        WHERE database = %(database)s
          AND table = %(table)s
          AND active
        GROUP BY
            database,
            table
    ) AS p
        ON t.database = p.database
       AND t.name = p.table
    WHERE t.database = %(database)s
      AND t.name = %(table)s
    """

    params: Mapping[str, Any] = {"database": database, "table": table}

    rows = client.query(sql, params)
    if not rows:
        raise LookupError(f"Table {database}.{table} not found in system.tables")

    (
        db,
        tbl,
        engine,
        uuid,
        comment,
        total_rows,
        total_bytes,
    ) = rows[0]

    return TableOverview(
        database=db,
        table=tbl,
        engine=engine,
        uuid=uuid or None,
        comment=comment or None,
        rows=int(total_rows) if total_rows is not None else None,
        bytes_on_disk=int(total_bytes) if total_bytes is not None else None,
    )
