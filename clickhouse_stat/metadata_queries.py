"""Queries against ClickHouse system tables.

Only metadata tables such as ``system.tables`` and ``system.parts`` are used
here. Business data itself is never scanned.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Mapping, Sequence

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


@dataclass
class PartInfo:
    """Metadata about a single part from ``system.parts``."""

    database: str
    table: str
    partition: str
    name: str
    path: str
    disk_name: str
    volume: str | None
    rows: int
    bytes_on_disk: int
    data_compressed_bytes: int
    data_uncompressed_bytes: int
    marks: int
    level: int
    active: bool
    modification_time: datetime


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


def get_active_parts(
    client: ClickHouseClient,
    *,
    database: str,
    table: str,
) -> Sequence[PartInfo]:
    """Return metadata about all active parts for a given table."""

    sql = """
    SELECT
        database,
        table,
        partition,
        name,
        path,
        disk_name,
        volume,
        rows,
        bytes_on_disk,
        data_compressed_bytes,
        data_uncompressed_bytes,
        marks,
        level,
        active,
        modification_time
    FROM system.parts
    WHERE database = %(database)s
      AND table = %(table)s
      AND active
    ORDER BY
        partition,
        name
    """

    params: Mapping[str, Any] = {"database": database, "table": table}

    rows = client.query(sql, params)

    parts: list[PartInfo] = []
    for row in rows:
        (
            db,
            tbl,
            partition,
            name,
            path,
            disk_name,
            volume,
            rows_,
            bytes_on_disk,
            data_compressed_bytes,
            data_uncompressed_bytes,
            marks,
            level,
            active,
            modification_time,
        ) = row

        parts.append(
            PartInfo(
                database=db,
                table=tbl,
                partition=partition,
                name=name,
                path=path,
                disk_name=disk_name,
                volume=volume,
                rows=int(rows_),
                bytes_on_disk=int(bytes_on_disk),
                data_compressed_bytes=int(data_compressed_bytes),
                data_uncompressed_bytes=int(data_uncompressed_bytes),
                marks=int(marks),
                level=int(level),
                active=bool(active),
                modification_time=modification_time,
            )
        )

    return parts
