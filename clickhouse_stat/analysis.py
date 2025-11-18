"""Derive high-level statistics and health indicators from ClickHouse metadata.

The functions in this module work with objects returned from
:mod:`clickhouse_stat.metadata_queries` and never touch business data
stored inside user tables.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, List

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


@dataclass
class HealthIssue:
    """A single health indicator for a table.

    ``level`` is one of ``info``, ``warning`` or ``critical``.
    """

    level: str
    code: str
    message: str


@dataclass
class TableHealthReport:
    """Combined view of basic statistics and derived health indicators."""

    stats: TableBasicStats
    issues: list[HealthIssue]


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


def build_health_report(parts: Iterable[PartInfo]) -> TableHealthReport:
    """Derive a :class:`TableHealthReport` from part metadata.

    The heuristics here are intentionally simple but highlight common
    operational issues such as excessive numbers of parts or heavily
    skewed partitions.
    """

    stats = compute_basic_stats(parts)
    issues: List[HealthIssue] = []

    # A few thousand parts already tend to put measurable pressure on merges
    # and query planning.
    if stats.total_parts > 3000:
        issues.append(
            HealthIssue(
                level="warning",
                code="too_many_parts",
                message=(
                    "Table has more than 3,000 active parts; this increases "
                    "query overhead and suggests that merges may be lagging."
                ),
            )
        )

    for partition in stats.partitions:
        if partition.parts > 800:
            issues.append(
                HealthIssue(
                    level="warning",
                    code="partition_many_parts",
                    message=(
                        f"Partition {partition.name!r} has {partition.parts} active "
                        "parts; consider reviewing partitioning or running OPTIMIZE."
                    ),
                )
            )

    if stats.total_parts > 0 and stats.total_bytes_on_disk > 0:
        avg_part_size = stats.total_bytes_on_disk / stats.total_parts
        avg_part_size_mb = avg_part_size / (1024 * 1024)
        # Rough heuristic: anything below 32 MiB is likely to be inefficient.
        if avg_part_size < 32 * 1024 * 1024:
            issues.append(
                HealthIssue(
                    level="info",
                    code="small_average_part_size",
                    message=(
                        "Average part size is below 32 MiB "
                        f"(~{avg_part_size_mb:.1f} MiB); many small parts can "
                        "increase overhead and degrade performance."
                    ),
                )
            )

    if stats.partitions and stats.total_bytes_on_disk > 0:
        heaviest = stats.partitions[0]
        share = heaviest.bytes_on_disk / stats.total_bytes_on_disk
        if share > 0.5:
            issues.append(
                HealthIssue(
                    level="info",
                    code="partition_size_skew",
                    message=(
                        f"Partition {heaviest.name!r} accounts for more than 50% "
                        "of the table's on-disk size; this may indicate data skew."
                    ),
                )
            )

    return TableHealthReport(stats=stats, issues=issues)
