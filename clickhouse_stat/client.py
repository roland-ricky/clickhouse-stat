"""Thin wrapper around :mod:`clickhouse_driver`.

This module centralises how a :class:`clickhouse_driver.Client` is created
from :class:`clickhouse_stat.config.ClickHouseConnectionConfig` and provides
simple helper methods for executing queries.
"""

from __future__ import annotations

from typing import Any, Iterable, Mapping, Sequence

import os

from clickhouse_driver import Client

from .config import ClickHouseConnectionConfig


def _resolve_password(password_env_var: str | None) -> str | None:
    """Return the password value from an environment variable.

    The codebase never contains the actual password. Instead, the name of
    the environment variable that carries the secret is provided via
    ``password_env_var``.
    """

    if not password_env_var:
        return None
    return os.getenv(password_env_var) or None


class ClickHouseClient:
    """Convenience wrapper around :class:`clickhouse_driver.Client`.

    The wrapper exists mainly to keep configuration and timeouts consistent
    and to provide a small surface that can be patched out in unit tests.
    """

    def __init__(self, config: ClickHouseConnectionConfig) -> None:
        password = _resolve_password(config.password_env_var)

        settings = dict(config.settings or {})

        connect_timeout = config.connect_timeout
        send_receive_timeout = config.send_receive_timeout

        # Map the generic timeout fields onto the parameters expected by
        # ``clickhouse_driver.Client``.
        kwargs: dict[str, Any] = {}
        if connect_timeout is not None:
            kwargs["connect_timeout"] = connect_timeout
        if send_receive_timeout is not None:
            kwargs["send_receive_timeout"] = send_receive_timeout

        self._client = Client(
            host=config.host,
            port=config.port,
            user=config.user,
            password=password,
            database=config.database,
            secure=config.secure,
            settings=settings,
            **kwargs,
        )

    def query(self, sql: str, params: Mapping[str, Any] | Sequence[Any] | None = None) -> Any:
        """Execute a query and return the result as given by the driver."""

        if params is None:
            return self._client.execute(sql)
        return self._client.execute(sql, params)

    def iter_query(self, sql: str, params: Mapping[str, Any] | Sequence[Any] | None = None) -> Iterable[Any]:
        """Execute a query and stream results row by row."""

        if params is None:
            yield from self._client.execute_iter(sql)
        else:
            yield from self._client.execute_iter(sql, params)

    def close(self) -> None:
        self._client.disconnect()
