"""Open WebUI sign-in through OCS accounts: the check EC2 Nginx runs before every request to `/`.

Nginx `auth_request` sends each request's headers here (no body). The answer is one of:

- 200 with `X-OCS-Email`, `X-OCS-Name`, `X-OCS-Role`, `X-OCS-Groups`: a signed-in OCS user. Nginx copies these
  into the request it passes to Open WebUI, which trusts them (`WEBUI_AUTH_TRUSTED_*_HEADER`).
- 200 with no identity headers: an Open WebUI API key (`sk-…`). Open WebUI checks the key itself.
- 401: no OCS sign-in, or an expired one. Nginx sends browsers to the OCS login page.
- 403: signed in, but the account may not use Open WebUI (a guest, when guests are off).
- 502: Flask couldn't be asked.

The same service also gives each student their LiteLLM API key for the pages profile (`/ocs/key`, keys.py).

Who the caller is comes from Flask `GET /api/id`, given the caller's `jwt_python_flask` cookie. Flask checks the
signature, the expiry and the password-change counter, so this service never needs Flask's secret. Answers are
cached for a short time per token so a page load doesn't become dozens of Flask calls.

Design and trade-offs: docs/decisions/0017-open-webui-sign-in-with-ocs-accounts.md and 0018-ocs-linked-litellm-keys.md
"""

import hashlib
import logging
import os
import re
import time
import urllib.parse
from collections import OrderedDict
from contextlib import asynccontextmanager
from dataclasses import dataclass, field

import httpx
from fastapi import FastAPI, Request, Response

from .keys import KeyService, KeyStore, LiteLLM, add_key_routes

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
logger = logging.getLogger("webui_auth")

UID_PATTERN = re.compile(r"^[A-Za-z0-9._-]{1,64}$")


def _csv(value: str) -> frozenset[str]:
    return frozenset(item.strip().lower() for item in value.split(",") if item.strip())


@dataclass
class Settings:
    flask_url: str = field(
        default_factory=lambda: os.environ.get("OCS_FLASK_URL", "https://flask.opencodingsociety.com").rstrip("/")
    )
    cookie_name: str = field(default_factory=lambda: os.environ.get("OCS_JWT_COOKIE", "jwt_python_flask"))
    # Open WebUI keys accounts by email. Flask emails aren't unique and can be "?", so the address is made from
    # the uid, which is unique. It never receives mail.
    email_domain: str = field(
        default_factory=lambda: os.environ.get("OCS_EMAIL_DOMAIN", "users.ai.opencodingsociety.com")
    )
    admin_uids: frozenset[str] = field(default_factory=lambda: _csv(os.environ.get("OCS_ADMIN_UIDS", "")))
    allow_limited: bool = field(
        default_factory=lambda: os.environ.get("OCS_ALLOW_LIMITED", "false").lower() == "true"
    )
    cache_seconds: float = field(default_factory=lambda: float(os.environ.get("OCS_CACHE_SECONDS", "60")))
    cache_max_entries: int = field(default_factory=lambda: int(os.environ.get("OCS_CACHE_MAX_ENTRIES", "5000")))
    timeout_seconds: float = field(default_factory=lambda: float(os.environ.get("OCS_TIMEOUT_SECONDS", "5")))
    # Student API keys (keys.py). The master key comes from its own root-only env file.
    litellm_url: str = field(default_factory=lambda: os.environ.get("OCS_LITELLM_URL", "http://127.0.0.1:4000").rstrip("/"))
    litellm_master_key: str = field(default_factory=lambda: os.environ.get("LITELLM_MASTER_KEY", ""))
    key_db_path: str = field(default_factory=lambda: os.environ.get("OCS_KEY_DB", "/var/lib/ocs-webui-auth/keys.db"))
    pages_origins: frozenset[str] = field(
        default_factory=lambda: frozenset(
            o.strip() for o in os.environ.get("OCS_PAGES_ORIGINS", "https://pages.opencodingsociety.com").split(",") if o.strip()
        )
    )
    public_api_url: str = field(
        default_factory=lambda: os.environ.get("OCS_PUBLIC_API_URL", "https://ai.opencodingsociety.com/v1")
    )
    chat_url: str = field(default_factory=lambda: os.environ.get("OCS_CHAT_URL", "https://ai.opencodingsociety.com/"))
    key_rpm_limit: int = field(default_factory=lambda: int(os.environ.get("OCS_KEY_RPM_LIMIT", "0")))
    key_max_parallel: int = field(default_factory=lambda: int(os.environ.get("OCS_KEY_MAX_PARALLEL", "0")))


@dataclass(frozen=True)
class Verdict:
    status: int
    headers: dict[str, str]
    # The OCS uid (lowercase) when status is 200 because of an OCS sign-in.
    uid: str | None = None


ANONYMOUS = Verdict(401, {})
API_KEY = Verdict(200, {})


class TTLCache:
    """Answers per token hash, oldest dropped first. One process, so a plain dict is enough."""

    def __init__(self, seconds: float, max_entries: int):
        self.seconds = seconds
        self.max_entries = max_entries
        self._items: OrderedDict[str, tuple[float, Verdict]] = OrderedDict()

    def get(self, key: str) -> Verdict | None:
        item = self._items.get(key)
        if item is None:
            return None
        expires, verdict = item
        if expires < time.monotonic():
            del self._items[key]
            return None
        return verdict

    def put(self, key: str, verdict: Verdict) -> None:
        self._items[key] = (time.monotonic() + self.seconds, verdict)
        self._items.move_to_end(key)
        while len(self._items) > self.max_entries:
            self._items.popitem(last=False)


def is_api_key_request(request: Request) -> bool:
    """Open WebUI API keys start with `sk-` and come as a Bearer token or in `x-api-key`."""
    authorization = request.headers.get("authorization", "")
    scheme, _, credentials = authorization.partition(" ")
    if scheme.lower() == "bearer" and credentials.strip().startswith("sk-"):
        return True
    return request.headers.get("x-api-key", "").strip().startswith("sk-")


def ocs_token(request: Request, cookie_name: str) -> str | None:
    # Split by hand: http.cookies stops quietly at the first malformed cookie, and every
    # *.opencodingsociety.com app shares this header, so one bad cookie mustn't hide ours.
    for part in request.headers.get("cookie", "").split(";"):
        name, _, value = part.strip().partition("=")
        if name == cookie_name and value:
            return value.strip('"')
    return None


def verdict_for_user(user: dict, settings: Settings) -> Verdict:
    uid = str(user.get("uid") or "")
    if not UID_PATTERN.match(uid):
        logger.warning("Refusing an OCS account whose uid can't be mapped to an address")
        return Verdict(403, {})
    if user.get("limited") and not settings.allow_limited:
        return Verdict(403, {})
    uid = uid.lower()
    name = str(user.get("name") or uid)
    ocs_role = re.sub(r"[^a-z0-9]+", "-", str(user.get("role") or "user").lower()).strip("-") or "user"
    return Verdict(
        200,
        {
            "X-OCS-Email": f"{uid}@{settings.email_domain}",
            # Open WebUI URL-decodes the name header, so any name survives the trip.
            "X-OCS-Name": urllib.parse.quote(name, safe=""),
            "X-OCS-Role": "admin" if uid in settings.admin_uids else "user",
            "X-OCS-Groups": f"ocs-{ocs_role}",
        },
        uid=uid,
    )


class Verifier:
    def __init__(self, settings: Settings, client: httpx.AsyncClient):
        self.settings = settings
        self.client = client
        self.cache = TTLCache(settings.cache_seconds, settings.cache_max_entries)

    async def check(self, request: Request) -> Verdict:
        """For Nginx: an Open WebUI API key passes without an identity, anything else needs OCS sign-in."""
        if is_api_key_request(request):
            return API_KEY
        return await self.identify(request)

    async def identify(self, request: Request) -> Verdict:
        """Who the OCS cookie belongs to. Never passes on an API key."""
        token = ocs_token(request, self.settings.cookie_name)
        if token is None:
            return ANONYMOUS
        key = hashlib.sha256(token.encode()).hexdigest()
        cached = self.cache.get(key)
        if cached is not None:
            return cached
        try:
            answer = await self.client.get(
                f"{self.settings.flask_url}/api/id",
                # Only the OCS cookie goes to Flask, none of the caller's other cookies.
                headers={"Cookie": f"{self.settings.cookie_name}={token}"},
                timeout=self.settings.timeout_seconds,
            )
        except httpx.HTTPError as exc:
            logger.warning("Flask /api/id unreachable: %s", type(exc).__name__)
            return Verdict(502, {})
        if answer.status_code in (401, 403):
            verdict = ANONYMOUS
        elif answer.status_code == 200:
            try:
                verdict = verdict_for_user(answer.json(), self.settings)
            except ValueError:
                logger.warning("Flask /api/id returned a body that isn't JSON")
                return Verdict(502, {})
        else:
            logger.warning("Flask /api/id answered %d", answer.status_code)
            return Verdict(502, {})
        self.cache.put(key, verdict)
        return verdict


def create_app(settings: Settings | None = None, transport: httpx.AsyncBaseTransport | None = None) -> FastAPI:
    settings = settings or Settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        async with httpx.AsyncClient(transport=transport, follow_redirects=False) as client:
            app.state.verifier = Verifier(settings, client)
            app.state.keys = KeyService(settings, app.state.verifier, LiteLLM(settings, client), KeyStore(settings.key_db_path))
            logger.info(
                "Open WebUI auth check starting: flask=%s admins=%d guests=%s cache=%ss litellm=%s master_key=%s",
                settings.flask_url,
                len(settings.admin_uids),
                "allowed" if settings.allow_limited else "refused",
                settings.cache_seconds,
                settings.litellm_url,
                "set" if settings.litellm_master_key else "MISSING",
            )
            yield

    app = FastAPI(title="OCS Open WebUI auth check", lifespan=lifespan, docs_url=None, redoc_url=None)

    @app.get("/check")
    async def check(request: Request) -> Response:
        verdict = await request.app.state.verifier.check(request)
        return Response(status_code=verdict.status, headers=verdict.headers)

    add_key_routes(app, settings)

    @app.get("/healthz")
    async def healthz() -> dict:
        return {"status": "ok"}

    return app


app = create_app()
