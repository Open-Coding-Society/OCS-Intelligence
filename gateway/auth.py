"""Authenticate trusted EC2 callers before they enter a wait line."""

from secrets import compare_digest

from fastapi import HTTPException, Security
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .config import settings

_bearer = HTTPBearer(auto_error=False)


async def verify_api_key(
    creds: HTTPAuthorizationCredentials | None = Security(_bearer),
) -> None:
    """Check the credential shared with the local key service."""
    if creds is None or creds.scheme.lower() != "bearer":
        raise HTTPException(status_code=401, detail="Missing or invalid authorization")
    key = settings.GATEWAY_INBOUND_API_KEY
    if (
        not key
        or key.startswith("CHANGE_ME")
        or not compare_digest(creds.credentials.encode(), key.encode())
    ):
        raise HTTPException(status_code=401, detail="Invalid API key")
