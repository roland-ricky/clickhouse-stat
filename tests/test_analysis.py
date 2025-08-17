from datetime import datetime

from clickhouse_stat.analysis import build_health_report, compute_basic_stats
from clickhouse_stat.metadata_queries import PartInfo


def _make_part(
    partition: str,
    rows: int,
    bytes_on_disk: int,
    *,
    compressed_bytes: int | None = None,
    uncompressed_bytes: int | None = None,
) -> PartInfo:
    if compressed_bytes is None:
        compressed_bytes = bytes_on_disk
    if uncompressed_bytes is None:
        uncompressed_bytes = bytes_on_disk * 2

    return PartInfo(
        database="analytics",
        table="big_analytics_table",
        partition=partition,
        name=f"{partition}_part",
        path="/var/lib/clickhouse/data/analytics/big_analytics_table",
        disk_name="default",
        volume=None,
        rows=rows,
        bytes_on_disk=bytes_on_disk,
        data_compressed_bytes=compressed_bytes,
        data_uncompressed_bytes=uncompressed_bytes,
        marks=128,
        level=0,
        active=True,
        modification_time=datetime(2025, 1, 1, 0, 0, 0),
    )


def test_compute_basic_stats_aggregates_rows_and_bytes() -> None:
    parts = [
        _make_part("p1", rows=100, bytes_on_disk=1024 * 1024),
        _make_part("p1", rows=200, bytes_on_disk=2 * 1024 * 1024),
        _make_part("p2", rows=50, bytes_on_disk=512 * 1024),
    ]

    stats = compute_basic_stats(parts)

    assert stats.total_rows == 350
    assert stats.total_parts == 3
    assert len(stats.partitions) == 2

    # Partition p1 should come first because it is larger on disk.
    assert stats.partitions[0].name == "p1"


def test_build_health_report_detects_many_parts() -> None:
    parts = [_make_part("p1", rows=1, bytes_on_disk=1024 * 1024) for _ in range(6000)]

    report = build_health_report(parts)

    codes = {issue.code for issue in report.issues}
    assert "too_many_parts" in codes
