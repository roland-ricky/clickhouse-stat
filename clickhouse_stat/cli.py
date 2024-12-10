"""Command line interface for the ClickHouse Table Inspector.

At this stage it only defines a small entrypoint that will be extended later
with real subcommands.
"""

from __future__ import annotations

import argparse


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="clickhouse-table-inspector",
        description=(
            "Inspect the physical layout and metadata of a ClickHouse table "
            "using only system tables."
        ),
    )

    # The actual analysis subcommands will be added later.
    parser.add_argument(
        "--version",
        action="store_true",
        help="Show program version and exit.",
    )

    return parser


def main(argv: list[str] | None = None) -> int:
    from . import __version__

    parser = build_parser()
    args = parser.parse_args(argv)

    if getattr(args, "version", False):
        print(__version__)
        return 0

    parser.print_help()
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
