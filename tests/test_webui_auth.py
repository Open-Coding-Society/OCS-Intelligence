"""Offline tests for the Open WebUI auth check (webui_auth/main.py). Flask is mocked."""

import urllib.parse

import httpx
import pytest
from fastapi.testclient import TestClient

from webui_auth.main import Settings, create_app

TOKEN = "eyJ.header.sig"


def make_client(handler, **overrides):
    settings = Settings(
        flask_url="https://flask.test",
        cookie_name="jwt_python_flask",
        email_domain="users.ai.test",
        admin_uids=frozenset({"teacher1"}),
        allow_limited=False,
        cache_seconds=60,
        cache_max_entries=100,
        timeout_seconds=1,
        litellm_url="http://litellm.test",
        litellm_master_key="master-test",
        key_db_path=":memory:",
        pages_origins=frozenset({"https://pages.test"}),
        public_api_url="https://ai.test/v1",
        chat_url="https://ai.test/",
        key_rpm_limit=0,
        key_max_parallel=0,
    )
    for name, value in overrides.items():
        setattr(settings, name, value)
    calls = []

    def recording(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return handler(request)

    app = create_app(settings, transport=httpx.MockTransport(recording))
    return TestClient(app), calls


def flask_user(**fields):
    user = {"uid": "Student1", "name": "Ana López", "role": "Student", "limited": False, "email": "?"}
    user.update(fields)
    return lambda request: httpx.Response(200, json=user)


def test_signed_in_user_gets_identity_headers_from_uid_not_email():
    client, calls = make_client(flask_user())
    with client:
        r = client.get("/check", headers={"Cookie": f"other=1; jwt_python_flask={TOKEN}"})
    assert r.status_code == 200
    assert r.headers["X-OCS-Email"] == "student1@users.ai.test"
    assert urllib.parse.unquote(r.headers["X-OCS-Name"]) == "Ana López"
    assert r.headers["X-OCS-Role"] == "user"
    assert r.headers["X-OCS-Groups"] == "ocs-student"
    # Only the OCS cookie is forwarded to Flask.
    assert calls[0].url == "https://flask.test/api/id"
    assert calls[0].headers["cookie"] == f"jwt_python_flask={TOKEN}"


def test_admin_uid_maps_to_admin_role():
    client, _ = make_client(flask_user(uid="Teacher1", role="Admin"))
    with client:
        r = client.get("/check", headers={"Cookie": f"jwt_python_flask={TOKEN}"})
    assert r.headers["X-OCS-Role"] == "admin"
    assert r.headers["X-OCS-Groups"] == "ocs-admin"


def test_no_cookie_is_401_without_calling_flask():
    client, calls = make_client(flask_user())
    with client:
        r = client.get("/check")
    assert r.status_code == 401
    assert "X-OCS-Email" not in r.headers
    assert calls == []


@pytest.mark.parametrize("status", [401, 403])
def test_flask_rejection_is_401(status):
    client, _ = make_client(lambda request: httpx.Response(status, json={"error": "Unauthorized"}))
    with client:
        r = client.get("/check", headers={"Cookie": f"jwt_python_flask={TOKEN}"})
    assert r.status_code == 401


def test_guest_refused_unless_allowed():
    client, _ = make_client(flask_user(limited=True, role="Guest"))
    with client:
        assert client.get("/check", headers={"Cookie": f"jwt_python_flask={TOKEN}"}).status_code == 403
    client, _ = make_client(flask_user(limited=True, role="Guest"), allow_limited=True)
    with client:
        r = client.get("/check", headers={"Cookie": f"jwt_python_flask={TOKEN}"})
    assert r.status_code == 200
    assert r.headers["X-OCS-Groups"] == "ocs-guest"


@pytest.mark.parametrize("uid", ["", "a b", "x@y", "../etc", "a" * 65])
def test_unmappable_uid_refused(uid):
    client, _ = make_client(flask_user(uid=uid))
    with client:
        r = client.get("/check", headers={"Cookie": f"jwt_python_flask={TOKEN}"})
    assert r.status_code == 403
    assert "X-OCS-Email" not in r.headers


@pytest.mark.parametrize(
    "headers",
    [{"Authorization": "Bearer sk-abc"}, {"Authorization": "bearer sk-abc"}, {"x-api-key": "sk-abc"}],
)
def test_api_key_passes_without_identity(headers):
    client, calls = make_client(flask_user())
    with client:
        r = client.get("/check", headers={**headers, "Cookie": f"jwt_python_flask={TOKEN}"})
    assert r.status_code == 200
    assert "X-OCS-Email" not in r.headers
    assert calls == []


def test_open_webui_session_token_still_needs_ocs_cookie():
    # The Open WebUI page sends its own JWT as a Bearer token; that is not an API key.
    client, _ = make_client(flask_user())
    with client:
        r = client.get("/check", headers={"Authorization": "Bearer eyJ.owui.jwt"})
    assert r.status_code == 401


def test_answers_are_cached_per_token():
    client, calls = make_client(flask_user())
    with client:
        for _ in range(3):
            client.get("/check", headers={"Cookie": f"jwt_python_flask={TOKEN}"})
        client.get("/check", headers={"Cookie": "jwt_python_flask=another"})
    assert len(calls) == 2


@pytest.mark.parametrize(
    "handler",
    [
        lambda request: httpx.Response(500),
        lambda request: httpx.Response(200, text="<html>"),
        lambda request: (_ for _ in ()).throw(httpx.ConnectError("down")),
    ],
)
def test_flask_failure_is_502_and_not_cached(handler):
    client, calls = make_client(handler)
    with client:
        assert client.get("/check", headers={"Cookie": f"jwt_python_flask={TOKEN}"}).status_code == 502
        assert client.get("/check", headers={"Cookie": f"jwt_python_flask={TOKEN}"}).status_code == 502
    assert len(calls) == 2


def test_malformed_cookie_header_still_finds_token():
    client, _ = make_client(flask_user())
    with client:
        r = client.get("/check", headers={"Cookie": f'bad="unterminated; jwt_python_flask={TOKEN}'})
    assert r.status_code == 200
