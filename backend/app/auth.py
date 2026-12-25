from uuid import UUID

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.db import settings

issuer = settings.supabase_url.rstrip("/") + "/auth/v1" if settings.supabase_url else None
keys = jwt.PyJWKClient(f"{issuer}/.well-known/jwks.json", timeout=5) if issuer else None


def current_user(credentials: HTTPAuthorizationCredentials = Depends(HTTPBearer())):
    if keys is None:
        raise HTTPException(503, "Configure SUPABASE_URL to enable authentication")
    token = credentials.credentials
    try:
        key = keys.get_signing_key_from_jwt(token)
        claims = jwt.decode(
            token, key.key, algorithms=["ES256", "RS256"], issuer=issuer,
            audience="authenticated", options={"require": ["exp", "sub"]},
        )
        return UUID(claims["sub"])
    except jwt.PyJWKClientConnectionError:
        raise HTTPException(503, "Authentication provider unavailable") from None
    except (jwt.PyJWTError, ValueError):
        raise HTTPException(401, "Invalid or expired access token") from None
