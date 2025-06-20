"""Rendering helpers for command line output.

The CLI supports a simple table-like text format as well as JSON output for
integration with other tools.
"""

from __future__ import annotations

import json
from typing import Any, Iterable, Mapping, Sequence, TextIO

import sys

from .analysis import TableHealthReport
from .metadata_queries import MergeStatus, MutationStatus, TableOverview


def _print(line: str, *, file: TextIO | None = None) -> None:
    if file is None:
        file = sys.stdout
    file.write(line + "\n")


def render_overview_table(overview: TableOverview, *, file: TextIO | None = None) -> None:
    """Render a basic human-readable summary of table metadata."""

    _print(f"Table: {overview.database}.{overview.table}", file=file)
    _print(f"Engine: {overview.engine}", file=file)
    if overview.uuid:
        _print(f"UUID: {overview.uuid}", file=file)
    if overview.comment:
        _print(f"Comment: {overview.comment}", file=file)
    if overview.rows is not None:
        _print(f"Rows (active parts): {overview.rows:,}", file=file)
    if overview.bytes_on_disk is not None:
        gib = overview.bytes_on_disk / (1024 ** 3)
        _print(
            "Bytes on disk (active parts): "
            f"{overview.bytes_on_disk:,} ({gib:.2f} GiB)",
            file=file,
        )


def render_overview_json(overview: TableOverview, *, file: TextIO | None = None) -> None:
    payload: Mapping[str, Any] = {
        "database": overview.database,
        "table": overview.table,
        "engine": overview.engine,
        "uuid": overview.uuid,
        "comment": overview.comment,
        "rows": overview.rows,
        "bytes_on_disk": overview.bytes_on_disk,
    }
    if file is None:
        file = sys.stdout
    json.dump(payload, file, indent=2, sort_keys=True)
    file.write("\n")


def render_health_report_table(
    report: TableHealthReport,
    merges: Sequence[MergeStatus] | None = None,
    mutations: Sequence[MutationStatus] | None = None,
    *,
    file: TextIO | None = None,
) -> None:
    """Render :class:`TableHealthReport` and optional system activity in text."""

    stats = report.stats

    _print(f"Total rows (active parts): {stats.total_rows:,}", file=file)
    gib_total = stats.total_bytes_on_disk / (1024 ** 3) if stats.total_bytes_on_disk else 0.0
    _print(
        "Total bytes on disk (active parts): "
        f"{stats.total_bytes_on_disk:,} ({gib_total:.2f} GiB)",
        file=file,
    )
    _print(f"Total parts: {stats.total_parts}", file=file)

    _print("\nTop partitions by size on disk:", file=file)
    header = f"{'Partition':20} {'Rows':>16} {'Bytes on disk':>18} {'Parts':>8}"
    _print(header, file=file)
    _print("-" * len(header), file=file)

    for partition in stats.partitions[:10]:
        _print(
            f"{partition.name:20} "
            f"{partition.rows:16,} "
            f"{partition.bytes_on_disk:18,} "
            f"{partition.parts:8}",
            file=file,
        )

    if report.issues:
        _print("\nHealth indicators:", file=file)
        for issue in report.issues:
            _print(f"- [{issue.level.upper()}] {issue.message}", file=file)
    else:
        _print("\nNo obvious health issues detected from system.parts metadata.", file=file)

    if merges:
        _print("\nOngoing merges (system.merges):", file=file)
        header = f"{'Result part':40} {'Elapsed(s)':>12} {'Progress':>10} {'Parts':>8}"
        _print(header, file=file)
        _print("-" * len(header), file=file)
        for merge in merges:
            _print(
                f"{merge.result_part_name:40} "
                f"{merge.elapsed:12.1f} "
                f"{merge.progress:10.2%} "
                f"{merge.num_parts:8}",
                file=file,
            )

    if mutations:
        _print("\nMutations (system.mutations):", file=file)
        header = f"{'Mutation ID':30} {'Done':>6} {'Parts done':>12} {'Parts to do':>12}"
        _print(header, file=file)
        _print("-" * len(header), file=file)
        for mut in mutations:
            _print(
                f"{mut.mutation_id:30} "
                f"{str(mut.is_done):>6} "
                f"{mut.parts_done:12} "
                f"{mut.parts_to_do:12}",
                file=file,
            )


def render_health_report_json(
    report: TableHealthReport,
    merges: Sequence[MergeStatus] | None = None,
    mutations: Sequence[MutationStatus] | None = None,
    *,
    file: TextIO | None = None,
) -> None:
    """Render :class:`TableHealthReport` and activity as a JSON document."""

    stats = report.stats

    payload: Mapping[str, Any] = {
        "stats": {
            "total_rows": stats.total_rows,
            "total_bytes_on_disk": stats.total_bytes_on_disk,
            "total_data_compressed_bytes": stats.total_data_compressed_bytes,
            "total_data_uncompressed_bytes": stats.total_data_uncompressed_bytes,
            "total_parts": stats.total_parts,
            "partitions": [
                {
                    "name": p.name,
                    "rows": p.rows,
                    "bytes_on_disk": p.bytes_on_disk,
                    "data_compressed_bytes": p.data_compressed_bytes,
                    "data_uncompressed_bytes": p.data_uncompressed_bytes,
                    "parts": p.parts,
                }
                for p in stats.partitions
            ],
        },
        "issues": [
            {
                "level": issue.level,
                "code": issue.code,
                "message": issue.message,
            }
            for issue in report.issues
        ],
    }

    if merges is not None:
        payload = dict(payload)
        payload["merges"] = [
            {
                "database": m.database,
                "table": m.table,
                "elapsed": m.elapsed,
                "progress": m.progress,
                "num_parts": m.num_parts,
                "result_part_name": m.result_part_name,
            }
            for m in merges
        ]

    if mutations is not None:
        payload = dict(payload)
        payload["mutations"] = [
            {
                "database": m.database,
                "table": m.table,
                "mutation_id": m.mutation_id,
                "command": m.command,
                "create_time": m.create_time.isoformat(),
                "is_done": m.is_done,
                "parts_to_do": m.parts_to_do,
                "parts_done": m.parts_done,
            }
            for m in mutations
        ]

    if file is None:
        file = sys.stdout
    json.dump(payload, file, indent=2, sort_keys=True)
    file.write("\n")
