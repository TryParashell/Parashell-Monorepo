import hashlib
import os
from functools import lru_cache

import jwt
from fastapi import Request
from litellm.proxy._types import ProxyException, UserAPIKeyAuth

from favicon_routes import register_favicon_routes

_CLOCK_LEEWAY_SECONDS = 10
_DEFAULT_WORKOS_ISSUER = "https://api.workos.com"

register_favicon_routes()


def _env(name: str, default: str = "") -> str:
    return (os.environ.get(name, default) or "").strip()


@lru_cache(maxsize=1)
def _jwks_client() -> jwt.PyJWKClient:
    client_id = _env("WORKOS_CLIENT_ID")
    if not client_id:
        raise RuntimeError("WORKOS_CLIENT_ID is not set")
    jwks_url = _env("WORKOS_JWKS_URL") or (
        f"https://api.workos.com/sso/jwks/{client_id}"
    )
    return jwt.PyJWKClient(jwks_url)


def _decode_workos_access_token(token: str) -> dict:
    client_id = _env("WORKOS_CLIENT_ID")
    try:
        signing_key = _jwks_client().get_signing_key_from_jwt(token)
        audience = _env("WORKOS_JWT_AUDIENCE")
        claims = jwt.decode(
            token,
            signing_key.key,
            algorithms=["RS256"],
            issuer=_env("WORKOS_JWT_ISSUER") or _DEFAULT_WORKOS_ISSUER,
            audience=audience or None,
            leeway=_CLOCK_LEEWAY_SECONDS,
            options={"require": ["exp", "sub"], "verify_aud": bool(audience)},
        )
    except (jwt.InvalidTokenError, jwt.PyJWKClientError, RuntimeError) as exc:
        raise ProxyException(
            message="Invalid or expired WorkOS access token",
            type="authentication_error",
            param="api_key",
            code=401,
        ) from exc

    token_client_id = claims.get("client_id")
    if token_client_id != client_id:
        raise ProxyException(
            message="WorkOS access token was issued for a different client",
            type="authentication_error",
            param="api_key",
            code=401,
        )

    sub = claims.get("sub")
    if not isinstance(sub, str) or not sub:
        raise ProxyException(
            message="WorkOS access token is missing a subject",
            type="authentication_error",
            param="api_key",
            code=401,
        )
    return claims


def _token_fingerprint(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _claim_str(claims: dict, *names: str) -> str | None:
    for name in names:
        value = claims.get(name)
        if isinstance(value, str) and value:
            return value
    return None


async def user_api_key_auth(request: Request, api_key: str) -> UserAPIKeyAuth:
    claims = _decode_workos_access_token(api_key)
    user_id = claims["sub"]
    org_id = _claim_str(claims, "org_id", "organization_id")
    email = _claim_str(claims, "email")

    return UserAPIKeyAuth(
        api_key=_token_fingerprint(api_key),
        user_id=user_id,
        end_user_id=user_id,
        user_email=email,
        org_id=org_id,
        team_id=org_id,
        metadata={
            "auth_provider": "workos",
            "workos_user_id": user_id,
            **({"workos_org_id": org_id} if org_id else {}),
            # Keep PII out of generic metadata unless explicitly needed.
        },
    )
