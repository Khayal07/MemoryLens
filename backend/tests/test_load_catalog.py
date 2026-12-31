"""The address of the hosted database is a secret, so no message may contain it."""

from types import SimpleNamespace

import pytest

from scripts import load_catalog


@pytest.mark.parametrize(
    "address",
    [
        "postgresql://owner:hunter2@127.0.0.1:1/neondb?connect_timeout=1",
        "postgresql://owner:hunter2@127.0.0.1:hunter2/neondb",
        "hunter2",
    ],
)
def test_errors_dont_show_the_address(monkeypatch, capsys, address):
    monkeypatch.setenv("TARGET_DATABASE_URL", address)
    monkeypatch.setattr(load_catalog, "_local_catalog", lambda _: ([{}], 1.0))
    with pytest.raises(SystemExit) as stop:
        load_catalog.main()
    printed = capsys.readouterr()
    for secret in ("hunter2", "owner", "127.0.0.1", "neondb"):
        assert secret not in f"{stop.value}{printed.out}{printed.err}"
    assert "connection string" in str(stop.value)


def test_says_when_the_local_database_is_off(monkeypatch):
    off = SimpleNamespace(database_url="postgresql://nobody@127.0.0.1:1/none?connect_timeout=1")
    monkeypatch.setattr(load_catalog, "get_settings", lambda: off)
    monkeypatch.setenv("TARGET_DATABASE_URL", "postgresql://u:p@host/db")
    with pytest.raises(SystemExit, match="docker compose"):
        load_catalog.main()


@pytest.mark.parametrize(
    ("shown", "used"),
    [
        ("ep-a-b-123-pooler.eu-central-1.aws.neon.tech", "ep-a-b-123.eu-central-1.aws.neon.tech"),
        ("ep-a-b-123.eu-central-1.aws.neon.tech", "ep-a-b-123.eu-central-1.aws.neon.tech"),
        ("my-pooler.example.com", "my-pooler.example.com"),
    ],
)
def test_tables_are_changed_over_the_direct_connection(shown, used):
    assert load_catalog.direct(f" postgresql://u:p@{shown}/db?sslmode=require\n").host == used


def test_stopping_by_hand_does_not_show_the_address(monkeypatch):
    def interrupted(_):
        try:
            raise RuntimeError("hunter2")
        except RuntimeError:
            raise KeyboardInterrupt from None

    monkeypatch.setenv("TARGET_DATABASE_URL", "postgresql://owner:hunter2@host/db")
    monkeypatch.setattr(load_catalog, "load", interrupted)
    with pytest.raises(SystemExit, match="Stopped") as stop:
        load_catalog.main()
    assert stop.value.__suppress_context__
