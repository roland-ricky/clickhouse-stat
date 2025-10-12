# Contributing

Thank you for your interest in improving ClickHouse Table Inspector.

## Development environment

1. Create and activate a virtual environment.
2. Install the project in editable mode together with its development
   dependencies:

   ```bash
   pip install -e .[dev]
   ```

3. Ensure you have access to a ClickHouse instance if you want to exercise
   the CLI against a real database. The unit tests themselves only rely on
   the Python APIs and do not talk to ClickHouse.

## Running tests

The test suite is written with `pytest`:

```bash
pytest
```

By default, tests do not require a running ClickHouse server. They only use
small in-memory fixtures to cover the analysis and configuration layers.

## Code style

The codebase aims to stay small and readable. When contributing changes,
please:

- Keep functions focused and well documented
- Add or update tests alongside behavioural changes
- Avoid introducing additional dependencies unless they clearly pull their
  weight

Pull requests that refactor existing code or improve diagnostics are welcome
as long as they keep the command line interface stable.
