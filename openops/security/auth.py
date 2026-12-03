"""OIDC/JWT verification and role-based authorization. Default deny."""
from dataclasses import dataclass
from typing import Iterable

import jwt


class AuthenticationError(Exception):
    pass


class AuthorizationError(Exception):
    pass


@dataclass(frozen=True)
class Principal:
    subject: str
    tenant_id: str
    roles: frozenset[str]


class OIDCVerifier:
    def __init__(
        self,
        *,
        issuer: str,
        audience: str,
        jwks_url: str,
        roles_claim: str = "roles",
        tenant_claim: str = "tenant_id",
    ):
        if not all((issuer, audience, jwks_url)):
            raise ValueError("OIDC issuer, audience and JWKS URL are required")
        self.issuer = issuer.rstrip("/")
        self.audience = audience
        self.roles_claim = roles_claim
        self.tenant_claim = tenant_claim
        self.jwks = jwt.PyJWKClient(jwks_url, cache_jwk_set=True, lifespan=300)

    def verify(self, token: str) -> Principal:
        try:
            key = self.jwks.get_signing_key_from_jwt(token)
            claims = jwt.decode(
                token,
                key.key,
                algorithms=["RS256", "ES256"],
                issuer=self.issuer,
                audience=self.audience,
                options={"require": ["exp", "iat", "iss", "aud", "sub"]},
                leeway=30,
            )
            subject = claims.get("sub")
            tenant_id = claims.get(self.tenant_claim)
            if not isinstance(subject, str) or not subject.strip():
                raise AuthenticationError("token subject is missing")
            if not isinstance(tenant_id, str) or not tenant_id.strip():
                raise AuthenticationError("tenant claim is missing")
            roles_value = claims.get(self.roles_claim, [])
            if isinstance(roles_value, str):
                roles = {roles_value}
            elif isinstance(roles_value, list) and all(isinstance(role, str) for role in roles_value):
                roles = set(roles_value)
            else:
                raise AuthenticationError("roles claim has an invalid format")
            return Principal(subject=subject, tenant_id=tenant_id, roles=frozenset(roles))
        except AuthenticationError:
            raise
        except Exception as exc:
            raise AuthenticationError("invalid bearer token") from exc


def authorize(principal: Principal, required_roles: Iterable[str]) -> None:
    required = set(required_roles)
    if "admin" in principal.roles or principal.roles.intersection(required):
        return
    raise AuthorizationError("insufficient role")
