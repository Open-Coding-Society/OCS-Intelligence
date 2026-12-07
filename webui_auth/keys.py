"""Each OCS student's LiteLLM API key, made automatically and shown on their pages profile (decision 0018).

`GET /ocs/key` returns the signed-in student's key, making one the first time, or again if LiteLLM no longer
accepts the stored one. `POST /ocs/key/regenerate` revokes it and makes a new one. Both are called by the pages
profile (a different origin), with the OCS cookie, so CORS allows exactly the configured pages origins.

LiteLLM stores keys only as hashes, so a key can't be read back from it. This service keeps each student's key in
a SQLite file readable only by the service, on EC2, the same host that holds LiteLLM's master key (which can make
any key). Keys are never written to logs, and they never go into a URL.
"""

import asyncio
import logging
import sqlite3
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

logger = logging.getLogger("webui_auth.keys")

NO_STORE = {"Cache-Control": "no-store"}


class KeyStore:
    def __init__(self, path: str):
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.execute("create table if not exists ocs_keys (uid text primary key, key text not null, created_at text not null)")
        self.db.commit()

    def get(self, uid: str) -> tuple[str, str] | None:
        row = self.db.execute("select key, created_at from ocs_keys where uid = ?", (uid,)).fetchone()
        return (row[0], row[1]) if row else None

    def put(self, uid: str, key: str) -> str:
        created = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
        self.db.execute(
            "insert into ocs_keys (uid, key, created_at) values (?, ?, ?) "
            "on conflict(uid) do update set key = excluded.key, created_at = excluded.created_at",
            (uid, key, created),
        )
        self.db.commit()
        return created

    def delete(self, uid: str) -> None:
        self.db.execute("delete from ocs_keys where uid = ?", (uid,))
        self.db.commit()


class LiteLLMError(Exception):
    pass


class LiteLLM:
    def __init__(self, settings, client: httpx.AsyncClient):
        self.settings = settings
        self.client = client

    def _admin(self) -> dict:
        return {"Authorization": f"Bearer {self.settings.litellm_master_key}"}

    async def models(self, key: str) -> list[str] | None:
        """The models this key may use, or None when LiteLLM rejects the key."""
        try:
            answer = await self.client.get(
                f"{self.settings.litellm_url}/v1/models",
                headers={"Authorization": f"Bearer {key}"},
                timeout=self.settings.timeout_seconds,
            )
        except httpx.HTTPError as exc:
            raise LiteLLMError(f"LiteLLM unreachable: {type(exc).__name__}") from exc
        if answer.status_code in (401, 403):
            return None
        if answer.status_code != 200:
            raise LiteLLMError(f"LiteLLM /v1/models answered {answer.status_code}")
        return sorted(item["id"] for item in answer.json().get("data", []))

    async def generate(self, uid: str) -> str:
        body = {
            "key_alias": f"ocs-{uid}-{time.strftime('%Y%m%d%H%M%S', time.gmtime())}",
            "user_id": f"ocs:{uid}",
            "metadata": {"source": "ocs-profile", "ocs_uid": uid},
        }
        if self.settings.key_rpm_limit:
            body["rpm_limit"] = self.settings.key_rpm_limit
        if self.settings.key_max_parallel:
            body["max_parallel_requests"] = self.settings.key_max_parallel
        try:
            answer = await self.client.post(
                f"{self.settings.litellm_url}/key/generate", json=body, headers=self._admin(),
                timeout=self.settings.timeout_seconds,
            )
        except httpx.HTTPError as exc:
            raise LiteLLMError(f"LiteLLM unreachable: {type(exc).__name__}") from exc
        if answer.status_code != 200:
            raise LiteLLMError(f"LiteLLM /key/generate answered {answer.status_code}")
        key = answer.json().get("key")
        if not isinstance(key, str) or not key:
            raise LiteLLMError("LiteLLM /key/generate returned no key")
        return key

    async def revoke(self, key: str) -> None:
        try:
            answer = await self.client.post(
                f"{self.settings.litellm_url}/key/delete", json={"keys": [key]}, headers=self._admin(),
                timeout=self.settings.timeout_seconds,
            )
        except httpx.HTTPError as exc:
            raise LiteLLMError(f"LiteLLM unreachable: {type(exc).__name__}") from exc
        # 404 or 400: the key is already gone, which is what we want.
        if answer.status_code not in (200, 400, 404):
            raise LiteLLMError(f"LiteLLM /key/delete answered {answer.status_code}")


class KeyService:
    def __init__(self, settings, verifier, litellm: LiteLLM, store: KeyStore):
        self.settings = settings
        self.verifier = verifier
        self.litellm = litellm
        self.store = store
        self._locks: dict[str, asyncio.Lock] = {}

    def _lock(self, uid: str) -> asyncio.Lock:
        return self._locks.setdefault(uid, asyncio.Lock())

    def _answer(self, key: str, created: str, models: list[str]) -> JSONResponse:
        return JSONResponse(
            {
                "key": key,
                "created_at": created,
                "base_url": self.settings.public_api_url,
                "chat_url": self.settings.chat_url,
                "models": models,
            },
            headers=NO_STORE,
        )

    async def _new_key(self, uid: str) -> tuple[str, str, list[str]]:
        key = await self.litellm.generate(uid)
        created = self.store.put(uid, key)
        logger.info("Made a LiteLLM key for OCS uid %s", uid)
        return key, created, await self.litellm.models(key) or []

    async def get(self, request: Request) -> JSONResponse:
        verdict = await self.verifier.identify(request)
        if verdict.uid is None:
            return error(verdict.status)
        async with self._lock(verdict.uid):
            try:
                stored = self.store.get(verdict.uid)
                if stored:
                    models = await self.litellm.models(stored[0])
                    if models is not None:
                        return self._answer(stored[0], stored[1], models)
                    logger.info("Stored key for OCS uid %s no longer works; making a new one", verdict.uid)
                return self._answer(*await self._new_key(verdict.uid))
            except LiteLLMError as exc:
                logger.warning("%s", exc)
                return error(502)

    async def regenerate(self, request: Request) -> JSONResponse:
        # Browsers send Origin on cross-site POSTs. Only the pages profile may replace a key, so a
        # form on another site can't revoke a student's key using their cookie.
        if request.headers.get("origin") not in self.settings.pages_origins:
            return error(403)
        verdict = await self.verifier.identify(request)
        if verdict.uid is None:
            return error(verdict.status)
        async with self._lock(verdict.uid):
            try:
                stored = self.store.get(verdict.uid)
                if stored:
                    await self.litellm.revoke(stored[0])
                    self.store.delete(verdict.uid)
                return self._answer(*await self._new_key(verdict.uid))
            except LiteLLMError as exc:
                logger.warning("%s", exc)
                return error(502)


MESSAGES = {
    401: "Sign in to OCS first.",
    403: "This account can't get an OCS AI key.",
    502: "The OCS AI service couldn't be reached. Try again in a minute.",
}


def error(status: int) -> JSONResponse:
    return JSONResponse({"error": MESSAGES.get(status, "Something went wrong.")}, status_code=status, headers=NO_STORE)


def add_key_routes(app: FastAPI, settings) -> None:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=sorted(settings.pages_origins),
        allow_credentials=True,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type", "X-Origin"],
        max_age=600,
    )

    @app.get("/ocs/key")
    async def get_key(request: Request) -> JSONResponse:
        return await request.app.state.keys.get(request)

    @app.post("/ocs/key/regenerate")
    async def regenerate_key(request: Request) -> JSONResponse:
        return await request.app.state.keys.regenerate(request)
