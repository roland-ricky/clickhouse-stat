# ClickHouse Table Inspector

ClickHouse Table Inspector is a small utility for inspecting the physical layout and basic health of large ClickHouse tables.

It focuses on metadata and the `system.*` tables to understand how a table is stored:

- Number and size of parts
- Distribution of data across partitions and disks
- Basic indicators of merge and mutation pressure

The tool is designed to be safe to run on production systems because it does not read or aggregate the business data itself. All insights come from ClickHouse metadata tables.
