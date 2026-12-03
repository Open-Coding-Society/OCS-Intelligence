"""API key authentication."""

from secrets import compare_digest

from fastapi import HTTPException, Security
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .config import settings

_bearer = HTTPBearer(auto_error=False)


async def verify_api_key(
    creds: HTTPAuthorizationCredentials | None = Security(_bearer),
) -> str:
    """Validate the Bearer token against configured public API keys."""
    if creds is None or creds.scheme.lower() != "bearer":
        raise HTTPException(status_code=401, detail="Missing or invalid authorization")
    provided = creds.credentials.encode()
    if not any(
        compare_digest(provided, key.encode())
        for key in settings.PUBLIC_API_KEYS
        if key and not key.startswith("CHANGE_ME")
    ):
        raise HTTPException(status_code=401, detail="Invalid API key")
    return creds.credentials
