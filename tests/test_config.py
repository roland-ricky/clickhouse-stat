from __future__ import annotations

from pathlib import Path

import os

from clickhouse_stat.config import load_connection_config


def test_cli_overrides_environment_and_file(monkeypatch, tmp_path):
    config_path = tmp_path / "config.yaml"
    config_path.write_text(
        """host: file-host
port: 9100
user: file-user
""",
        encoding="utf8",
    )

    monkeypatch.setenv("CLICKHOUSE_HOST", "env-host")
    monkeypatch.setenv("CLICKHOUSE_USER", "env-user")

    cfg = load_connection_config(
        cli_overrides={"host": "cli-host", "user": "cli-user"},
        config_path=str(config_path),
    )

    assert cfg.host == "cli-host"
    assert cfg.user == "cli-user"
    assert cfg.port == 9100
