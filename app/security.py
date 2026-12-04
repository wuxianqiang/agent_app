from __future__ import annotations

import os
from typing import Any

import jwt
from fastapi import Header, HTTPException
from jwt import InvalidTokenError


def _jwt_options() -> dict[str, Any]:
    options: dict[str, Any] = {"verify_signature": True, "verify_exp": True}
    if os.getenv("JWT_ISSUER"):
        options["verify_iss"] = True
    else:
        options["verify_iss"] = False
    if os.getenv("JWT_AUDIENCE"):
        options["verify_aud"] = True
    else:
        options["verify_aud"] = False
    return options


async def current_user_id(authorization: str | None = Header(default=None)) -> str:
    """Resolve identity from a verified bearer token, never from request JSON."""
    dev_enabled = os.getenv("DEV_AUTH_ENABLED", "false").lower() == "true"
    if not authorization:
        if dev_enabled:
            return os.getenv("DEV_USER_ID", "local-dev-user")
        raise HTTPException(status_code=401, detail="Missing bearer token")

    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise HTTPException(status_code=401, detail="Expected Bearer token")

    secret = os.getenv("JWT_SECRET", "")
    if not secret:
        raise HTTPException(status_code=500, detail="JWT_SECRET is not configured")

    try:
        claims = jwt.decode(
            token,
            secret,
            algorithms=[os.getenv("JWT_ALGORITHM", "HS256")],
            issuer=os.getenv("JWT_ISSUER") or None,
            audience=os.getenv("JWT_AUDIENCE") or None,
            options=_jwt_options(),
        )
    except InvalidTokenError as exc:
        raise HTTPException(status_code=401, detail="Invalid bearer token") from exc

    subject = claims.get("sub")
    if not isinstance(subject, str) or not subject.strip():
        raise HTTPException(status_code=401, detail="Token must contain a non-empty sub claim")
    return subject
