"""The admin routes are closed unless a token is configured and sent."""

from types import SimpleNamespace

import pytest

from app.api.v1 import admin
from app.core.errors import NotFoundError, UnauthorizedError


def _patch_token(monkeypatch, token):
    monkeypatch.setattr(admin, "get_settings", lambda: SimpleNamespace(admin_token=token))


def test_require_admin_blank_token_is_404(monkeypatch):
    _patch_token(monkeypatch, "")
    with pytest.raises(NotFoundError):
        admin.require_admin("anything")


def test_require_admin_wrong_token_is_401(monkeypatch):
    _patch_token(monkeypatch, "secret")
    with pytest.raises(UnauthorizedError):
        admin.require_admin("nope")
    with pytest.raises(UnauthorizedError):
        admin.require_admin(None)


def test_require_admin_correct_token_passes(monkeypatch):
    _patch_token(monkeypatch, "secret")
    assert admin.require_admin("secret") is None
