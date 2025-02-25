"""Derive high-level statistics from ClickHouse metadata.

The functions in this module work with objects returned from
:mod:`clickhouse_stat.metadata_queries` and never touch business data
stored inside user tables.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Mapping

from .metadata_queries import PartInfo


@dataclass
class PartitionStats:
    """Aggregated statistics for a single partition."""

    name: str
    rows: int
    bytes_on_disk: int
    data_compressed_bytes: int
    data_uncompressed_bytes: int
    parts: int


@dataclass
class TableBasicStats:
    """Basic statistics derived from ``system.parts`` for a table."""

    total_rows: int
    total_bytes_on_disk: int
    total_data_compressed_bytes: int
    total_data_uncompressed_bytes: int
    total_parts: int
    partitions: list[PartitionStats]


def compute_basic_stats(parts: Iterable[PartInfo]) -> TableBasicStats:
    """Compute overall and per-partition statistics from part metadata."""

    total_rows = 0
    total_bytes_on_disk = 0
    total_data_compressed_bytes = 0
    total_data_uncompressed_bytes = 0

    per_partition: dict[str, PartitionStats] = {}

    for part in parts:
        total_rows += part.rows
        total_bytes_on_disk += part.bytes_on_disk
        total_data_compressed_bytes += part.data_compressed_bytes
        total_data_uncompressed_bytes += part.data_uncompressed_bytes

        stats = per_partition.get(part.partition)
        if stats is None:
            stats = PartitionStats(
                name=part.partition,
                rows=0,
                bytes_on_disk=0,
                data_compressed_bytes=0,
                data_uncompressed_bytes=0,
                parts=0,
            )
            per_partition[part.partition] = stats

        stats.rows += part.rows
        stats.bytes_on_disk += part.bytes_on_disk
        stats.data_compressed_bytes += part.data_compressed_bytes
        stats.data_uncompressed_bytes += part.data_uncompressed_bytes
        stats.parts += 1

    # Order partitions by size on disk to highlight the heaviest ones first.
    partitions_sorted = sorted(
        per_partition.values(), key=lambda p: p.bytes_on_disk, reverse=True
    )

    return TableBasicStats(
        total_rows=total_rows,
        total_bytes_on_disk=total_bytes_on_disk,
        total_data_compressed_bytes=total_data_compressed_bytes,
        total_data_uncompressed_bytes=total_data_uncompressed_bytes,
        total_parts=sum(p.parts for p in per_partition.values()),
        partitions=partitions_sorted,
    )
