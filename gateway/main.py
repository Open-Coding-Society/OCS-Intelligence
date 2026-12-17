"""OCS Intelligence EC2 admission gateway — FastAPI application."""

import logging
from contextlib import aclosing, asynccontextmanager

from anyio import CancelScope
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse, Response, StreamingResponse
from starlette.types import Receive, Scope, Send

from .auth import verify_api_key
from .config import settings
from .lanes import ClientGone, Lane, LaneFull, lanes
from .proxy import ProxyError, close_client, proxy_blocking, proxy_get, proxy_streaming

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(name)s %(levelname)s %(message)s",
)
logger = logging.getLogger("gateway")


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings.validate_credentials()
    logger.info(
        "Admission gateway starting: upstream=%s A=%s inflight=%d B=%s inflight=%d waiters=%d",
        settings.UPSTREAM_URL,
        settings.GROUP_A_MODEL_ALIAS,
        settings.GROUP_A_INFLIGHT,
        settings.GROUP_B_MODEL_ALIAS,
        settings.GROUP_B_INFLIGHT,
        settings.MAX_WAITERS_PER_WORKER,
    )
    if settings.RIG2_MODEL_ALIAS:
        logger.info(
            "Rig 2 lane: upstream=%s model=%s inflight=%d key=%s",
            settings.RIG2_UPSTREAM_URL,
            settings.RIG2_MODEL_ALIAS,
            settings.RIG2_INFLIGHT,
            "set" if settings.RIG2_UPSTREAM_API_KEY else "MISSING",
        )
    if settings.MACMINI_MODEL_ALIAS:
        logger.info(
            "Mac mini lane: upstream=%s model=%s inflight=%d key=%s",
            settings.MACMINI_UPSTREAM_URL,
            settings.MACMINI_MODEL_ALIAS,
            settings.MACMINI_INFLIGHT,
            "set" if settings.MACMINI_UPSTREAM_API_KEY else "MISSING",
        )
    yield
    await close_client()
    logger.info("Admission gateway stopped")


app = FastAPI(title="OCS Admission Gateway", lifespan=lifespan)


def _lane_full_error() -> HTTPException:
    return HTTPException(
        status_code=429,
        detail={
            "error": {
                "message": "Too many requests. Please retry later.",
                "type": "rate_limit_error",
                "code": "rate_limit_exceeded",
            }
        },
        headers={"Retry-After": "15"},
    )


def _unknown_model_error(model: str) -> HTTPException:
    available = list(lanes.keys())
    return HTTPException(
        status_code=404,
        detail={
            "error": {
                "message": f"Model '{model}' not found. Available models: {available}",
                "type": "invalid_request_error",
                "code": "model_not_found",
            }
        },
    )


@app.get("/healthz")
async def healthz():
    """Gateway process liveness."""
    return {"status": "ok"}


async def _extra_models(alias: str, name: str) -> list[dict]:
    """A separately hosted lane's model entries (Rig 2, the Mac minis), or [] if off or not answering."""
    lane = lanes.get(alias) if alias else None
    if lane is None:
        return []
    try:
        status, result = await proxy_get(
            "/v1/models", lane.upstream_key, base_url=lane.upstream_url
        )
    except Exception:
        logger.warning("%s /v1/models failed; not listing it", name)
        return []
    if status != 200 or not isinstance(result, dict):
        logger.warning("%s /v1/models returned %d; not listing it", name, status)
        return []
    return result.get("data", [])


async def _rig2_models() -> list[dict]:
    return await _extra_models(settings.RIG2_MODEL_ALIAS, "Rig 2")


async def _macmini_models() -> list[dict]:
    return await _extra_models(settings.MACMINI_MODEL_ALIAS, "Mac mini")


@app.get("/v1/models", dependencies=[Depends(verify_api_key)])
async def list_models():
    """Proxy model list (Rig 1, plus Rig 2 and the Mac minis if configured); occupies no lane."""
    try:
        status, result = await proxy_get("/v1/models", settings.RIG1_UPSTREAM_API_KEY)
    except Exception:
        logger.exception("Upstream /v1/models failed")
        raise HTTPException(status_code=502, detail="Upstream communication failed")
    if isinstance(result, dict):
        if status == 200:
            result.setdefault("data", []).extend(await _rig2_models())
            result["data"].extend(await _macmini_models())
        return JSONResponse(status_code=status, content=result)
    return Response(content=result, status_code=status)


@app.post("/v1/chat/completions", dependencies=[Depends(verify_api_key)])
async def chat_completions(request: Request):
    """Admit into a per-model lane, then proxy to the rig orchestrator."""
    body = await request.json()
    model = body.get("model", "")
    is_stream = bool(body.get("stream", False))

    lane = lanes.get(model)
    if lane is None:
        raise _unknown_model_error(model)

    if is_stream:
        stream_options = body.get("stream_options")
        if stream_options is not None and not isinstance(stream_options, dict):
            raise HTTPException(status_code=400, detail="stream_options must be an object")
        # LiteLLM uses the final worker usage frame for accounting and decides
        # whether to expose that frame according to the original client options.
        body["stream_options"] = {**(stream_options or {}), "include_usage": True}

    try:
        await lane.enter_line()
    except LaneFull:
        raise _lane_full_error()

    if is_stream:
        return _handle_streaming(request, lane, body)
    return await _handle_blocking(request, lane, body)


def _handle_streaming(request: Request, lane: Lane, body: dict) -> StreamingResponse:
    started = False

    async def event_generator():
        nonlocal started
        started = True
        acquired = False
        try:
            async with aclosing(lane.wait_streaming(request)) as waiting:
                async for item in waiting:
                    if item is None:
                        acquired = True
                        break
                    yield item
            async with aclosing(
                proxy_streaming(
                    "/v1/chat/completions",
                    body,
                    lane.upstream_key,
                    base_url=lane.upstream_url,
                )
            ) as upstream:
                async for chunk in upstream:
                    if await request.is_disconnected():
                        logger.info("Client disconnected, stopping stream (%s)", lane.name)
                        break
                    yield chunk
        except ClientGone:
            logger.info("Client gone while queued or streaming (%s)", lane.name)
            return
        except ProxyError as e:
            logger.error("Upstream error: %d (%s)", e.status_code, lane.name)
            yield (
                f'data: {{"error": {{"message": "Upstream error", '
                f'"code": {e.status_code}}}}}\n\n'
            ).encode()
            yield b"data: [DONE]\n\n"
        except Exception:
            logger.exception("Streaming error (%s)", lane.name)
            yield b'data: {"error": {"message": "Internal error"}}\n\n'
            yield b"data: [DONE]\n\n"
        finally:
            if acquired:
                lane.release()

    events = event_generator()

    class LaneStreamingResponse(StreamingResponse):
        async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
            try:
                await super().__call__(scope, receive, send)
            finally:
                # ASGI send can fail before the first iteration or at a yield.
                with CancelScope(shield=True):
                    await events.aclose()
                    if not started:
                        await lane.leave_line()

    return LaneStreamingResponse(
        events,
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


async def _handle_blocking(request: Request, lane: Lane, body: dict):
    acquired = False
    try:
        await lane.wait_blocking(request)
        acquired = True
    except ClientGone:
        return Response(status_code=499)

    try:
        status, result = await proxy_blocking(
            "/v1/chat/completions",
            body,
            lane.upstream_key,
            base_url=lane.upstream_url,
        )
        if isinstance(result, dict):
            return JSONResponse(status_code=status, content=result)
        return Response(content=result, status_code=status)
    except ProxyError as e:
        return JSONResponse(
            status_code=e.status_code,
            content={"error": {"message": "Upstream error", "code": e.status_code}},
        )
    except Exception:
        logger.exception("Blocking request error (%s)", lane.name)
        raise HTTPException(status_code=502, detail="Upstream communication failed")
    finally:
        if acquired:
            lane.release()
