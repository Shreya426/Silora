import time
from typing import Annotated, Any
from uuid import uuid4

import httpx
import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi import Depends
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.auth import Membership, require_workspace
from app.config import Settings
from app.main import create_app

URL = "https://synthetic.example"
USER = str(uuid4())
WORKSPACE = str(uuid4())


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch) -> TestClient:
    api = create_app(
        Settings(supabase_url=URL, supabase_publishable_key=SecretStr("sb_publishable_fixture"))
    )  # type: ignore[arg-type]

    @api.get("/admin/{workspace_id}")
    def admin(member: Annotated[Membership, Depends(require_workspace("admin", "owner"))]) -> str:
        return member.role

    keys = {kid: ec.generate_private_key(ec.SECP256R1()) for kid in ("first", "next")}

    def lookup(kid: str) -> jwt.PyJWK:
        if kid not in keys:
            raise jwt.PyJWKClientError("unknown key")
        return jwt.PyJWK.from_json(jwt.algorithms.ECAlgorithm.to_jwk(keys[kid].public_key()))

    monkeypatch.setattr(api.state.auth.jwks_client, "get_signing_key", lookup)

    def token(kid: str = "first", **extra: Any) -> str:
        now = int(time.time())
        claims = {
            "sub": USER,
            "aud": "authenticated",
            "iss": URL + "/auth/v1",
            "role": "authenticated",
            "iat": now,
            "exp": now + 60,
        }
        return jwt.encode(
            {**claims, **extra},
            keys.get(kid, keys["first"]),
            algorithm="ES256",
            headers={"kid": kid},
        )

    api.state.token = token
    return TestClient(api)


def test_identity(client: Any) -> None:
    for kid in ("first", "next"):
        token = client.app.state.token(kid)
        assert client.get("/api/v1/me", headers={"Authorization": "Bearer " + token}).json() == {
            "user_id": USER
        }


def test_small_issuer_clock_skew(client: Any) -> None:
    token = client.app.state.token(iat=int(time.time()) + 15)
    assert client.get("/api/v1/me", headers={"Authorization": "Bearer " + token}).status_code == 200


def test_missing_and_invalid(client: Any) -> None:
    sign = client.app.state.token
    for token in [
        "",
        "broken",
        sign(exp=1),
        sign(exp=int(time.time()) - 1),
        sign(iat=int(time.time()) + 45),
        sign(iss="other"),
        sign(aud="other"),
        sign(role="service_role"),
        sign(is_anonymous=True),
        sign(sub="bad"),
        sign("unknown"),
        sign()[:-8] + "AAAAAAAA",
    ]:
        response = client.get(
            "/api/v1/me", headers={"Authorization": "Bearer " + token} if token else {}
        )
        assert response.status_code == 401
        assert response.headers["www-authenticate"] == "Bearer"


@pytest.mark.parametrize(
    ("role", "status"),
    [
        ("owner", 200),
        ("admin", 200),
        ("member", 403),
        ("reviewer", 403),
        ("", 403),
        ("foreign", 403),
    ],
)
def test_roles(client: Any, monkeypatch: pytest.MonkeyPatch, role: str, status: int) -> None:
    token = client.app.state.token()

    def lookup(url: str, **kwargs: Any) -> httpx.Response:
        assert kwargs["headers"]["Authorization"] == "Bearer " + token
        assert kwargs["params"]["user_id"] == "eq." + USER
        assert kwargs["params"]["active"] == "eq.true"
        assert kwargs["params"]["workspace_id"] == "eq." + WORKSPACE
        rows = (
            [
                {
                    "role": "owner" if role == "foreign" else role,
                    "user_id": USER,
                    "workspace_id": str(uuid4()) if role == "foreign" else WORKSPACE,
                    "active": True,
                }
            ]
            if role
            else []
        )
        return httpx.Response(200, json=rows, request=httpx.Request("GET", url))

    monkeypatch.setattr(httpx, "get", lookup)
    assert (
        client.get("/admin/" + WORKSPACE, headers={"Authorization": "Bearer " + token}).status_code
        == status
    )


def test_investigation_denies_foreign_and_anonymous(
    client: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = f"/api/v1/workspaces/{WORKSPACE}/cases/{uuid4()}/investigations"
    assert client.get(path).status_code == 401
    monkeypatch.setattr(
        httpx,
        "get",
        lambda url, **kwargs: httpx.Response(200, json=[], request=httpx.Request("GET", url)),
    )
    headers = {"Authorization": "Bearer " + client.app.state.token()}
    assert client.get(path, headers=headers).status_code == 403
    assert client.post(path, headers=headers, json={}).status_code == 403


def test_reference_workspace_is_authenticated_and_read_only(client: Any) -> None:
    path = "/api/v1/workspaces/sahya"
    assert client.get(path).status_code == 401
    copies = []
    for actor in [USER, str(uuid4())]:
        headers = {"Authorization": "Bearer " + client.app.state.token(sub=actor)}
        response = client.get(path, headers=headers)
        assert response.status_code == 200
        assert "no-store" in response.headers["cache-control"]
        copies.append(response.content)
        for method in ["post", "patch", "delete"]:
            assert client.request(method, path, headers=headers, json={}).status_code in {
                403,
                405,
                422,
            }
        assert client.get(path, headers=headers).content == response.content
    assert copies[0] == copies[1]
