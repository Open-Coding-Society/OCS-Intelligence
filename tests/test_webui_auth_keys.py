"""Offline tests for the student key endpoints (webui_auth/keys.py). Flask and LiteLLM are mocked."""

import json

import httpx
from fastapi.testclient import TestClient

from webui_auth.main import Settings, create_app

COOKIE = {"Cookie": "jwt_python_flask=tok-a"}
PAGES = "https://pages.test"


class FakeServices:
    """Flask answers /api/id per token; LiteLLM keeps a set of live keys."""

    def __init__(self, users=None):
        self.users = users or {"tok-a": {"uid": "Ada", "name": "Ada", "role": "Student", "limited": False}}
        self.live: set[str] = set()
        self.generated = 0
        self.calls: list[tuple[str, str, dict]] = []
        self.fail_generate = False

    def __call__(self, request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content) if request.content else {}
        self.calls.append((request.method, request.url.path, body))
        host, path = request.url.host, request.url.path
        if host == "flask.test" and path == "/api/id":
            token = request.headers.get("cookie", "").partition("=")[2]
            user = self.users.get(token)
            return httpx.Response(200, json=user) if user else httpx.Response(401)
        if host == "litellm.test" and path == "/v1/models":
            key = request.headers["authorization"].removeprefix("Bearer ")
            if key not in self.live:
                return httpx.Response(401)
            return httpx.Response(200, json={"data": [{"id": "qwen3.8:27b"}, {"id": "bonsai2.5:27b"}]})
        if host == "litellm.test" and path == "/key/generate":
            assert request.headers["authorization"] == "Bearer master-test"
            if self.fail_generate:
                return httpx.Response(500)
            self.generated += 1
            key = f"sk-new-{self.generated}"
            self.live.add(key)
            return httpx.Response(200, json={"key": key})
        if host == "litellm.test" and path == "/key/delete":
            assert request.headers["authorization"] == "Bearer master-test"
            for key in body["keys"]:
                self.live.discard(key)
            return httpx.Response(200, json={"deleted_keys": body["keys"]})
        return httpx.Response(404)


def make(services: FakeServices, **overrides) -> TestClient:
    settings = Settings(
        flask_url="https://flask.test", cookie_name="jwt_python_flask", email_domain="users.ai.test",
        admin_uids=frozenset(), allow_limited=False, cache_seconds=60, cache_max_entries=100, timeout_seconds=1,
        litellm_url="http://litellm.test", litellm_master_key="master-test", key_db_path=":memory:",
        pages_origins=frozenset({PAGES}), public_api_url="https://ai.test/v1", chat_url="https://ai.test/",
        key_rpm_limit=0, key_max_parallel=0,
    )
    for name, value in overrides.items():
        setattr(settings, name, value)
    return TestClient(create_app(settings, transport=httpx.MockTransport(services)))


def test_first_visit_makes_a_key_and_later_visits_return_the_same_one():
    services = FakeServices()
    with make(services) as client:
        first = client.get("/ocs/key", headers=COOKIE)
        second = client.get("/ocs/key", headers=COOKIE)
    assert first.status_code == 200
    data = first.json()
    assert data["key"] == "sk-new-1"
    assert data["base_url"] == "https://ai.test/v1"
    assert data["chat_url"] == "https://ai.test/"
    assert data["models"] == ["bonsai2.5:27b", "qwen3.8:27b"]
    assert first.headers["cache-control"] == "no-store"
    assert second.json()["key"] == "sk-new-1"
    assert services.generated == 1
    generate = next(body for method, path, body in services.calls if path == "/key/generate")
    assert generate["user_id"] == "ocs:ada"
    assert generate["key_alias"].startswith("ocs-ada-")
    assert generate["metadata"]["ocs_uid"] == "ada"


def test_a_key_revoked_in_litellm_is_replaced_on_the_next_visit():
    services = FakeServices()
    with make(services) as client:
        client.get("/ocs/key", headers=COOKIE)
        services.live.clear()  # an operator deleted it in the LiteLLM admin site
        again = client.get("/ocs/key", headers=COOKIE)
    assert again.json()["key"] == "sk-new-2"


def test_regenerate_revokes_the_old_key_and_returns_a_new_one():
    services = FakeServices()
    with make(services) as client:
        client.get("/ocs/key", headers=COOKIE)
        r = client.post("/ocs/key/regenerate", headers={**COOKIE, "Origin": PAGES})
    assert r.status_code == 200
    assert r.json()["key"] == "sk-new-2"
    assert "sk-new-1" not in services.live
    assert ("POST", "/key/delete", {"keys": ["sk-new-1"]}) in services.calls


def test_regenerate_from_another_site_is_refused():
    services = FakeServices()
    with make(services) as client:
        client.get("/ocs/key", headers=COOKIE)
        for origin in ({}, {"Origin": "https://evil.example"}):
            assert client.post("/ocs/key/regenerate", headers={**COOKIE, **origin}).status_code == 403
    assert "sk-new-1" in services.live


def test_not_signed_in_and_guests_get_no_key():
    services = FakeServices({"tok-g": {"uid": "guest1", "role": "Guest", "limited": True}})
    with make(services) as client:
        assert client.get("/ocs/key").status_code == 401
        assert client.get("/ocs/key", headers={"Cookie": "jwt_python_flask=bad"}).status_code == 401
        assert client.get("/ocs/key", headers={"Cookie": "jwt_python_flask=tok-g"}).status_code == 403
    assert services.generated == 0


def test_an_openwebui_api_key_is_not_a_sign_in_here():
    services = FakeServices()
    with make(services) as client:
        assert client.get("/ocs/key", headers={"Authorization": "Bearer sk-anything"}).status_code == 401


def test_litellm_failure_is_502_and_stores_nothing():
    services = FakeServices()
    services.fail_generate = True
    with make(services) as client:
        assert client.get("/ocs/key", headers=COOKIE).status_code == 502
        services.fail_generate = False
        assert client.get("/ocs/key", headers=COOKIE).json()["key"] == "sk-new-1"


def test_cors_allows_only_the_pages_origin_with_credentials():
    services = FakeServices()
    with make(services) as client:
        ok = client.options("/ocs/key", headers={"Origin": PAGES, "Access-Control-Request-Method": "GET",
                                                 "Access-Control-Request-Headers": "content-type,x-origin"})
        bad = client.options("/ocs/key", headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "GET"})
        get = client.get("/ocs/key", headers={**COOKIE, "Origin": PAGES})
    assert ok.status_code == 200
    assert ok.headers["access-control-allow-origin"] == PAGES
    assert ok.headers["access-control-allow-credentials"] == "true"
    assert "access-control-allow-origin" not in bad.headers
    assert get.headers["access-control-allow-origin"] == PAGES


def test_optional_limits_are_sent_to_litellm():
    services = FakeServices()
    with make(services, key_rpm_limit=20, key_max_parallel=2) as client:
        client.get("/ocs/key", headers=COOKIE)
    generate = next(body for method, path, body in services.calls if path == "/key/generate")
    assert generate["rpm_limit"] == 20
    assert generate["max_parallel_requests"] == 2
