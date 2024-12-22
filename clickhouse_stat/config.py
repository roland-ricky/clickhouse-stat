"""Configuration helpers for ClickHouse connections.

The module centralises how connection and table selection settings are
resolved from different sources:

1. Command-line arguments (highest priority)
2. Environment variables
3. Optional YAML configuration file

No secrets are stored in the codebase. Passwords are read from environment
variables only, optionally via an indirection using the name of the variable
that contains the actual password.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping, MutableMapping

import os

try:
    import yaml  # type: ignore[import]
except Exception:  # pragma: no cover - optional dependency at runtime
    yaml = None  # type: ignore[assignment]


@dataclass
class ClickHouseConnectionConfig:
    """Connection settings for a ClickHouse server.

    Password handling is intentionally indirect: the actual password value
    is never stored on this object. Instead, the name of the environment
    variable that holds the password can be provided via ``password_env_var``.
    """

    host: str = "127.0.0.1"
    port: int = 9000
    user: str = "default"
    database: str | None = None
    table: str | None = None
    password_env_var: str | None = None
    secure: bool = False
    connect_timeout: float | None = None
    send_receive_timeout: float | None = None
    settings: MutableMapping[str, Any] | None = None


def _load_yaml_config(path: str | os.PathLike[str] | None) -> Mapping[str, Any]:
    if not path:
        return {}

    cfg_path = Path(path)
    if not cfg_path.exists():
        return {}

    if yaml is None:
        raise RuntimeError(
            "PyYAML is required to load configuration files but is not installed."
        )

    with cfg_path.open("r", encoding="utf8") as fh:
        data = yaml.safe_load(fh) or {}

    if not isinstance(data, dict):
        raise ValueError(f"Configuration file {cfg_path} must contain a mapping at top level.")

    return data


def _env(key: str, default: Any | None = None) -> Any | None:
    value = os.getenv(key)
    return value if value is not None else default


def load_connection_config(
    *,
    cli_overrides: Mapping[str, Any] | None = None,
    config_path: str | os.PathLike[str] | None = None,
) -> ClickHouseConnectionConfig:
    """Build a :class:`ClickHouseConnectionConfig` from different sources.

    ``cli_overrides`` is expected to be a mapping where values coming from
    the command line are already parsed into appropriate Python types. It has
    the highest precedence and can override both environment variables and
    configuration files.
    """

    cli_overrides = dict(cli_overrides or {})

    file_cfg = _load_yaml_config(config_path) if config_path else {}

    # Values from environment variables.
    env_cfg: dict[str, Any] = {
        "host": _env("CLICKHOUSE_HOST"),
        "port": _env("CLICKHOUSE_PORT"),
        "user": _env("CLICKHOUSE_USER"),
        "database": _env("CLICKHOUSE_DATABASE"),
        "table": _env("CLICKHOUSE_TABLE"),
        "password_env_var": _env("CLICKHOUSE_PASSWORD_ENV_VAR"),
        "secure": _env("CLICKHOUSE_SECURE"),
        "connect_timeout": _env("CLICKHOUSE_CONNECT_TIMEOUT"),
        "send_receive_timeout": _env("CLICKHOUSE_SEND_RECEIVE_TIMEOUT"),
    }

    def _merge(*layers: Mapping[str, Any]) -> dict[str, Any]:
        merged: dict[str, Any] = {}
        for layer in layers:
            for key, value in layer.items():
                if value is not None:
                    merged[key] = value
        return merged

    # Precedence: file < env < CLI overrides.
    combined = _merge(file_cfg, env_cfg, cli_overrides)

    # Normalise and coerce some values.
    host = str(combined.get("host") or "127.0.0.1")

    port_raw = combined.get("port", 9000)
    try:
        port = int(port_raw)
    except (TypeError, ValueError):  # pragma: no cover - defensive
        raise ValueError(f"Invalid port value: {port_raw!r}")

    user = str(combined.get("user") or "default")
    database = combined.get("database")
    table = combined.get("table")
    password_env_var = combined.get("password_env_var")

    secure_raw = combined.get("secure", False)
    if isinstance(secure_raw, str):
        secure = secure_raw.lower() in {"1", "true", "yes", "on"}
    else:
        secure = bool(secure_raw)

    def _to_float(name: str) -> float | None:
        raw = combined.get(name)
        if raw in (None, "", "null"):
            return None
        try:
            return float(raw)
        except (TypeError, ValueError) as exc:  # pragma: no cover - defensive
            raise ValueError(f"Invalid {name} value: {raw!r}") from exc

    connect_timeout = _to_float("connect_timeout")
    send_receive_timeout = _to_float("send_receive_timeout")

    settings = combined.get("settings") or {}
    if not isinstance(settings, MutableMapping):  # pragma: no cover - defensive
        raise ValueError("settings must be a mapping if provided")

    return ClickHouseConnectionConfig(
        host=host,
        port=port,
        user=user,
        database=database,
        table=table,
        password_env_var=password_env_var,
        secure=secure,
        connect_timeout=connect_timeout,
        send_receive_timeout=send_receive_timeout,
        settings=settings,
    )
