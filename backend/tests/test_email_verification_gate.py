"""Password signups can't use Kindred until they confirm their email."""
import asyncio

import pytest
from fastapi import HTTPException
from starlette.requests import Request

import dependencies
from security import create_access_token


class _Users:
    def __init__(self, user):
        self.user = user

    async def find_one(self, query, projection=None):
        return dict(self.user) if self.user and query.get("id") == self.user["id"] else None


def _request(path: str, token: str) -> Request:
    return Request({
        "type": "http",
        "method": "GET",
        "path": path,
        "headers": [(b"authorization", f"Bearer {token}".encode())],
        "query_string": b"",
    })


def _user(**extra):
    return {"id": "u1", "email": "host@example.org", "community_id": "c1", "role": "host", **extra}


def _call(monkeypatch, user, path):
    monkeypatch.setattr(dependencies, "users_collection", _Users(user))
    token = create_access_token(user["id"], {"community_id": "c1", "role": "host"})
    return asyncio.run(dependencies.get_current_user(_request(path, token)))


def test_unverified_user_is_blocked_from_the_app(monkeypatch):
    with pytest.raises(HTTPException) as exc:
        _call(monkeypatch, _user(email_verified=False), "/api/events")
    assert exc.value.status_code == 403
    assert "verify your email" in exc.value.detail


@pytest.mark.parametrize("path", ["/api/auth/me", "/api/auth/verify/resend"])
def test_unverified_user_can_see_themselves_and_resend(monkeypatch, path):
    assert _call(monkeypatch, _user(email_verified=False), path)["id"] == "u1"


@pytest.mark.parametrize("extra", [{}, {"email_verified": True}, {"email_verified": None}])
def test_verified_and_older_accounts_pass(monkeypatch, extra):
    assert _call(monkeypatch, _user(**extra), "/api/events")["id"] == "u1"
