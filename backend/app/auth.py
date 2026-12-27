from uuid import UUID

import jwt
from app.operations import limit
from fastapi import Request, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.db import settings

issuer = settings.supabase_url.rstrip("/") + "/auth/v1" if settings.supabase_url else None
keys = jwt.PyJWKClient(f"{issuer}/.well-known/jwks.json", timeout=5) if issuer else None


def current_user(request: Request, credentials: HTTPAuthorizationCredentials = Depends(HTTPBearer())):
    if keys is None:
        raise HTTPException(503, "Configure SUPABASE_URL to enable authentication")
    token = credentials.credentials
    try:
        key = keys.get_signing_key_from_jwt(token)
        claims = jwt.decode(
            token, key.key, algorithms=["ES256", "RS256"], issuer=issuer,
            audience="authenticated", options={"require": ["exp", "sub"]},
        )
        owner = UUID(claims["sub"])
        limit(owner, request.url.path)
        return owner
    except jwt.PyJWKClientConnectionError:
        raise HTTPException(503, "Authentication provider unavailable") from None
    except (jwt.PyJWTError, ValueError):
        raise HTTPException(401, "Invalid or expired access token") from None
