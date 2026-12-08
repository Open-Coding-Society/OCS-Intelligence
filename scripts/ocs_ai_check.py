#!/usr/bin/env python3
"""End-to-end check of OCS AI in production as a real OCS account (stdlib only).

Signs in to Flask, opens the chat site with the cookie, signs in to Open WebUI, lists its models, gets the
profile API key from /ocs/key, uses that key on the public API (model list and a short chat to every model),
then logs out and checks that /ocs/key refuses. Credentials come from the repo's gitignored .env:

    OCS_TEST_UID=...
    OCS_TEST_PASSWORD='...'

Usage: python3 scripts/ocs_ai_check.py [--no-chat]
Exit code 0 when every step passed. Never prints the password, the cookie or the key.
Runbook: docs/operations/open-webui.md
"""

import http.cookiejar
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

PAGES = "https://pages.opencodingsociety.com"
FLASK = "https://flask.opencodingsociety.com"
AI = "https://ai.opencodingsociety.com"


def load_env() -> dict:
    env = {}
    path = Path(__file__).resolve().parent.parent / ".env"
    for line in path.read_text().splitlines():
        key, sep, value = line.partition("=")
        if sep and key.startswith("OCS_TEST_"):
            env[key.strip()] = value.strip().strip("'\"")
    if not env.get("OCS_TEST_UID") or not env.get("OCS_TEST_PASSWORD"):
        sys.exit("Set OCS_TEST_UID and OCS_TEST_PASSWORD in .env")
    return env


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *_args, **_kwargs):
        return None


jar = http.cookiejar.CookieJar()
opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar), NoRedirect)


def call(url, method="GET", data=None, headers=None, timeout=180):
    h = {"Origin": PAGES, **(headers or {})}
    if data is not None:
        h["Content-Type"] = "application/json"
    request = urllib.request.Request(url, data=json.dumps(data).encode() if data is not None else None,
                                     headers=h, method=method)
    try:
        with opener.open(request, timeout=timeout) as response:
            status, body = response.status, response.read()
    except urllib.error.HTTPError as exc:
        status, body = exc.code, exc.read()
    try:
        return status, json.loads(body)
    except ValueError:
        return status, None


def main() -> int:
    env = load_env()
    chat = "--no-chat" not in sys.argv
    failures = 0

    def step(name, ok, detail=""):
        nonlocal failures
        failures += not ok
        print(f"{'PASS' if ok else 'FAIL'}  {name}{('  ' + detail) if detail else ''}")
        return ok

    status, _ = call(f"{FLASK}/api/authenticate", "POST", {"uid": env["OCS_TEST_UID"], "password": env["OCS_TEST_PASSWORD"]})
    if not step("Flask sign-in", status == 200, str(status)):
        return 1
    status, me = call(f"{FLASK}/api/id")
    step("Flask /api/id", status == 200, f"uid={me.get('uid') if me else None}")
    status, _ = call(f"{AI}/", headers={"Accept": "text/html"})
    step("chat site opens with the OCS cookie (no login redirect)", status == 200, str(status))
    status, owui = call(f"{AI}/api/v1/auths/signin", "POST", {"email": "", "password": ""})
    token = owui.get("token") if isinstance(owui, dict) else None
    step("Open WebUI sign-in", status == 200 and bool(token), f"{owui.get('email')} role={owui.get('role')}" if owui else str(status))
    status, models = call(f"{AI}/api/models", headers={"Authorization": f"Bearer {token}"})
    chat_models = [m["id"] for m in models.get("data", [])] if isinstance(models, dict) else []
    step("Open WebUI models", status == 200 and len(chat_models) >= 1, ", ".join(chat_models))
    status, first = call(f"{AI}/ocs/key")
    key = first.get("key") if isinstance(first, dict) else None
    step("profile key /ocs/key", status == 200 and bool(key), str(status))
    status, again = call(f"{AI}/ocs/key")
    step("same key on the next visit", status == 200 and isinstance(again, dict) and again.get("key") == key)
    api_headers = {"Authorization": f"Bearer {key}", "Origin": ""}
    status, listed = call(f"{AI}/v1/models", headers=api_headers)
    api_models = [m["id"] for m in listed.get("data", [])] if isinstance(listed, dict) else []
    step("public API /v1/models with the profile key", status == 200 and bool(api_models), ", ".join(api_models))
    if chat:
        for model in api_models:
            status, _ = call(f"{AI}/v1/chat/completions", "POST",
                                  {"model": model, "messages": [{"role": "user", "content": "Say ok"}], "max_tokens": 16},
                                  api_headers, timeout=600)
            step(f"public API chat: {model}", status == 200, str(status))
    status, _ = call(f"{FLASK}/api/authenticate", "DELETE")
    step("Flask logout", status == 200, str(status))
    status, _ = call(f"{AI}/ocs/key")
    step("/ocs/key refuses after logout", status == 401, str(status))
    print("all passed" if not failures else f"{failures} failed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
