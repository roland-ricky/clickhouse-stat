"""Command line interface for the ClickHouse Table Inspector."""

from __future__ import annotations

import argparse
from typing import Any, Mapping

from .config import ClickHouseConnectionConfig, load_connection_config
from .client import ClickHouseClient
from .metadata_queries import get_active_parts, get_table_overview
from .analysis import build_health_report


def _add_connection_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--config",
        dest="config_path",
        help="Path to a YAML configuration file.",
    )
    parser.add_argument("--host", help="ClickHouse host name or address.")
    parser.add_argument(
        "--port",
        type=int,
        help="ClickHouse TCP port (default: 9000).",
    )
    parser.add_argument(
        "--user",
        help="ClickHouse user name.",
    )
    parser.add_argument(
        "--password-env-var",
        dest="password_env_var",
        help=(
            "Name of the environment variable that contains the ClickHouse "
            "password. The program never stores the password itself."
        ),
    )
    parser.add_argument(
        "--database",
        help="Database that contains the target table.",
    )
    parser.add_argument(
        "--table",
        help="Name of the table to inspect.",
    )
    parser.add_argument(
        "--secure",
        action="store_true",
        help="Use TLS to connect to ClickHouse.",
    )
    parser.add_argument(
        "--connect-timeout",
        type=float,
        dest="connect_timeout",
        help="Connection timeout in seconds.",
    )
    parser.add_argument(
        "--send-receive-timeout",
        type=float,
        dest="send_receive_timeout",
        help="Timeout for send/receive operations in seconds.",
    )


def _connection_overrides_from_args(args: argparse.Namespace) -> Mapping[str, Any]:
    keys = [
        "host",
        "port",
        "user",
        "database",
        "table",
        "password_env_var",
        "secure",
        "connect_timeout",
        "send_receive_timeout",
    ]
    overrides: dict[str, Any] = {}
    for key in keys:
        if hasattr(args, key):
            value = getattr(args, key)
            if value is not None:
                overrides[key] = value
    return overrides


def _build_connection_config(args: argparse.Namespace) -> ClickHouseConnectionConfig:
    overrides = _connection_overrides_from_args(args)
    return load_connection_config(cli_overrides=overrides, config_path=args.config_path)


def _cmd_overview(args: argparse.Namespace) -> int:
    config = _build_connection_config(args)

    if not config.database or not config.table:
        raise SystemExit(
            "Both database and table must be specified via CLI, environment "
            "variables or the configuration file."
        )

    client = ClickHouseClient(config)
    try:
        overview = get_table_overview(
            client,
            database=config.database,
            table=config.table,
        )
    finally:
        client.close()

    print(f"Table: {overview.database}.{overview.table}")
    print(f"Engine: {overview.engine}")
    if overview.uuid:
        print(f"UUID: {overview.uuid}")
    if overview.comment:
        print(f"Comment: {overview.comment}")
    if overview.rows is not None:
        print(f"Rows (active parts): {overview.rows:,}")
    if overview.bytes_on_disk is not None:
        gib = overview.bytes_on_disk / (1024 ** 3)
        print(f"Bytes on disk (active parts): {overview.bytes_on_disk:,} ({gib:.2f} GiB)")

    return 0


def _cmd_analyze(args: argparse.Namespace) -> int:
    config = _build_connection_config(args)

    if not config.database or not config.table:
        raise SystemExit(
            "Both database and table must be specified via CLI, environment "
            "variables or the configuration file."
        )

    client = ClickHouseClient(config)
    try:
        parts = get_active_parts(
            client,
            database=config.database,
            table=config.table,
        )
    finally:
        client.close()

    if not parts:
        print("No active parts found for the selected table.")
        return 0

    report = build_health_report(parts)
    stats = report.stats

    print(f"Total rows (active parts): {stats.total_rows:,}")
    gib_total = stats.total_bytes_on_disk / (1024 ** 3)
    print(
        "Total bytes on disk (active parts): "
        f"{stats.total_bytes_on_disk:,} ({gib_total:.2f} GiB)"
    )
    print(f"Total parts: {stats.total_parts}")

    print("\nTop partitions by size on disk:")
    header = f"{'Partition':20} {'Rows':>16} {'Bytes on disk':>18} {'Parts':>8}"
    print(header)
    print("-" * len(header))
    for partition in stats.partitions[:10]:
        print(
            f"{partition.name:20} "
            f"{partition.rows:16,} "
            f"{partition.bytes_on_disk:18,} "
            f"{partition.parts:8}"
        )

    if report.issues:
        print("\nHealth indicators:")
        for issue in report.issues:
            print(f"- [{issue.level.upper()}] {issue.message}")
    else:
        print("\nNo obvious health issues detected from system.parts metadata.")

    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="clickhouse-table-inspector",
        description=(
            "Inspect the physical layout and metadata of a ClickHouse table "
            "using only system tables."
        ),
    )

    parser.add_argument(
        "--version",
        action="store_true",
        help="Show program version and exit.",
    )

    subparsers = parser.add_subparsers(dest="command")

    # Basic metadata view for a single table.
    overview_parser = subparsers.add_parser(
        "overview",
        help="Show basic metadata about a table from system tables.",
    )
    _add_connection_arguments(overview_parser)
    overview_parser.set_defaults(func=_cmd_overview)

    # Aggregate view over parts.
    analyze_parser = subparsers.add_parser(
        "analyze",
        help="Compute statistics and health indicators from system.parts.",
    )
    _add_connection_arguments(analyze_parser)
    analyze_parser.set_defaults(func=_cmd_analyze)

    return parser


def main(argv: list[str] | None = None) -> int:
    from . import __version__

    parser = build_parser()
    args = parser.parse_args(argv)

    if getattr(args, "version", False):
        print(__version__)
        return 0

    if not getattr(args, "command", None):
        parser.print_help()
        return 1

    func = getattr(args, "func", None)
    if func is None:
        parser.print_help()
        return 1

    return int(func(args))


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
