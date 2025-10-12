# ClickHouse Table Inspector

ClickHouse Table Inspector is a small utility for inspecting the physical
layout and basic health of large ClickHouse tables.

It focuses on metadata and the `system.*` tables to understand how a table is
stored:

- Number and size of parts
- Distribution of data across partitions and disks
- Basic indicators of merge and mutation pressure

The tool is designed to be safe to run on production systems because it does
not read or aggregate the business data itself. All insights come from
ClickHouse metadata tables.

## Installation

The project is packaged as a regular Python module and can be installed into
an existing environment that already has `clickhouse-driver` available:

```bash
pip install .
```

After installation, the `clickhouse-table-inspector` command becomes
available on the `PATH`.

## Configuration

Connection details can be supplied through a combination of:

- Command-line arguments
- Environment variables
- An optional YAML configuration file (for non-secret defaults)

The following environment variables are understood:

- `CLICKHOUSE_HOST` – ClickHouse host (default: `127.0.0.1`)
- `CLICKHOUSE_PORT` – TCP port (default: `9000`)
- `CLICKHOUSE_USER` – user name (default: `default`)
- `CLICKHOUSE_DATABASE` – database that contains the table
- `CLICKHOUSE_TABLE` – table to inspect
- `CLICKHOUSE_PASSWORD_ENV_VAR` – name of the environment variable that holds the password

Secrets such as passwords should always be supplied via environment
variables. The program only ever sees the name of the variable that contains
the secret, not the secret itself.

## Usage

A typical invocation might look like this:

```bash
CLICKHOUSE_PASSWORD_ENV_VAR=CLICKHOUSE_PASSWORD \
CLICKHOUSE_PASSWORD="your-password" \
clickhouse-table-inspector analyze \
  --host 127.0.0.1 \
  --port 9000 \
  --user readonly \
  --database analytics \
  --table big_analytics_table
```

To obtain a JSON document instead of human-readable text, add
`--format json` to the command. Additional flags are available to include
information about ongoing merges and mutations.

For convenience, the repository also contains a small shell script in
`scripts/run_analysis.sh` that wires common environment variables into a
call to the CLI.

## Architecture overview

The project is intentionally small and organised into a few focused modules:

- `clickhouse_stat.config` – reads connection settings from the command line,
  environment variables and optional YAML files
- `clickhouse_stat.client` – wraps `clickhouse_driver.Client` and applies
  configuration consistently
- `clickhouse_stat.metadata_queries` – houses all SQL that touches
  `system.tables`, `system.parts`, `system.merges` and `system.mutations`
- `clickhouse_stat.analysis` – derives aggregate statistics and simple health
  indicators from metadata
- `clickhouse_stat.render` – turns analysis results into either a plain text
  report or JSON document
- `clickhouse_stat.cli` – command line entrypoint and argument parsing

This layout makes it straightforward to extend the tool with additional
checks or different output formats while keeping each layer focused on a
single responsibility.
