import time
from collections.abc import Callable
from typing import Annotated, Literal
from uuid import UUID

import httpx
import jwt
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, SecretStr, TypeAdapter

from app.config import Settings

Role = Literal["owner", "admin", "reviewer", "member"]
Bearer = Annotated[HTTPAuthorizationCredentials | None, Depends(HTTPBearer(auto_error=False))]


class Identity(BaseModel):
    user_id: UUID
    token: SecretStr


class Membership(BaseModel):
    workspace_id: UUID
    user_id: UUID
    role: Role
    active: Literal[True]


class SupabaseAuthorization:
    def __init__(self, settings: Settings) -> None:
        self.pool: httpx.BaseTransport | None = None
        self.supabase_origin = (
            str(settings.supabase_url).rstrip("/") if settings.supabase_url else ""
        )
        self.publishable_key = settings.supabase_publishable_key
        self.issuer = self.supabase_origin + "/auth/v1"
        self.jwks_client = (
            jwt.PyJWKClient(
                str(settings.supabase_jwks_url)
                if settings.supabase_jwks_url
                else self.issuer + "/.well-known/jwks.json",
                timeout=4,
                lifespan=300,
            )
            if self.supabase_origin
            else None
        )

    def verify_access_token(self, token: str) -> Identity:
        if not self.jwks_client:
            raise HTTPException(503, "Authentication unavailable")
        try:
            if len(token) > 8192 or not token.isascii():
                raise ValueError
            header = jwt.get_unverified_header(token)
            kid = header.get("kid")
            if (
                not isinstance(kid, str)
                or not 0 < len(kid) <= 128
                or header.get("alg") not in ("ES256", "RS256")
            ):
                raise ValueError
            key = self.jwks_client.get_signing_key(kid)
            if key.algorithm_name != header["alg"]:
                raise ValueError
            claims = jwt.decode(
                token,
                key.key,
                algorithms=[key.algorithm_name],
                issuer=self.issuer,
                audience="authenticated",
                options={
                    "require": ["sub", "iss", "aud", "exp", "iat", "role"],
                    "strict_aud": True,
                    "verify_iat": False,
                },
            )
            # Bound issuer clock skew independently. exp and nbf retain zero leeway.
            issued_at = claims["iat"]
            if (
                type(issued_at) is not int
                or issued_at > time.time() + 30
                or issued_at >= claims["exp"]
            ):
                raise ValueError
            if claims["role"] != "authenticated" or claims.get("is_anonymous", False) is not False:
                raise ValueError
            return Identity(user_id=UUID(claims["sub"]), token=SecretStr(token))
        except jwt.PyJWKClientConnectionError:
            raise HTTPException(503, "Authentication unavailable") from None
        except (jwt.PyJWTError, ValueError, TypeError, OverflowError, AttributeError):
            raise unauthorized() from None

    def _get(
        self, url: str, *, params: dict[str, str], headers: dict[str, str], timeout: int
    ) -> httpx.Response:
        if self.pool is None:
            return httpx.get(url, params=params, headers=headers, timeout=timeout)
        with httpx.Client(transport=self.pool, trust_env=False, timeout=timeout) as client:
            return client.get(url, params=params, headers=headers)

    def get_active_membership(self, identity: Identity, workspace_id: UUID) -> Membership:
        if not self.publishable_key:
            raise HTTPException(503, "Authorization unavailable")
        try:
            response = self._get(
                self.supabase_origin + "/rest/v1/workspace_memberships",
                params={
                    "workspace_id": f"eq.{workspace_id}",
                    "user_id": f"eq.{identity.user_id}",
                    "active": "eq.true",
                    "select": "workspace_id,user_id,role,active",
                    "limit": "2",
                },
                headers={
                    "apikey": self.publishable_key.get_secret_value(),
                    "Authorization": "Bearer " + identity.token.get_secret_value(),
                },
                timeout=5,
            )
            if response.status_code == 401:
                raise unauthorized()
            if response.status_code == 403:
                raise HTTPException(403, "Access denied")
            response.raise_for_status()
            rows = TypeAdapter(list[Membership]).validate_json(response.content)
        except (httpx.HTTPError, ValueError):
            raise HTTPException(503, "Authorization unavailable") from None
        if (
            len(rows) != 1
            or rows[0].workspace_id != workspace_id
            or rows[0].user_id != identity.user_id
        ):
            raise HTTPException(403, "Access denied")
        return rows[0]


def unauthorized() -> HTTPException:
    return HTTPException(
        401, "Invalid or missing access token", headers={"WWW-Authenticate": "Bearer"}
    )


def current_user(request: Request, credentials: Bearer) -> Identity:
    if not credentials:
        raise unauthorized()
    auth: SupabaseAuthorization = request.app.state.auth
    identity = auth.verify_access_token(credentials.credentials)
    request.state.actor = identity.user_id
    return identity


def require_workspace(*roles: Role) -> Callable[..., Membership]:
    def authorize(
        request: Request, workspace_id: UUID, user: Annotated[Identity, Depends(current_user)]
    ) -> Membership:
        auth: SupabaseAuthorization = request.app.state.auth
        membership = auth.get_active_membership(user, workspace_id)
        if roles and membership.role not in roles:
            raise HTTPException(403, "Access denied")
        return membership

    return authorize
