
from dataclasses import dataclass

import jwt
from jwt import PyJWKClient
from jwt.exceptions import (
    InvalidTokenError,
    PyJWKClientConnectionError,
    PyJWKClientError,
)


class AuthenticationError(Exception):
    pass


class AuthenticationUnavailableError(Exception):
    pass


@dataclass(frozen=True)
class AuthenticatedIdentity:
    subject: str
    issuer: str


class CognitoTokenVerifier:

    def __init__(
        self,
        issuer: str,
        client_id: str,
    ):
        if not issuer.startswith("https://") or not client_id:
            raise ValueError("Invalid Cognito configuration")

        self.issuer = issuer
        self.client_id = client_id

        self.jwks_client = PyJWKClient(
            f"{issuer}/.well-known/jwks.json",
            cache_jwk_set=True,
            lifespan=300,
            timeout=5,
        )

    def verify(
        self,
        token: str,
    ) -> AuthenticatedIdentity:

        try:
            header = jwt.get_unverified_header(token)

            if header.get("alg") != "RS256":
                raise AuthenticationError(
                    "Unsupported signing algorithm"
                )

            kid = header.get("kid")

            if not isinstance(kid, str) or not kid:
                raise AuthenticationError(
                    "Missing signing key identifier"
                )

            signing_key = self.jwks_client.get_signing_key(kid)

            claims = jwt.decode(
                token,
                signing_key.key,
                algorithms=["RS256"],
                issuer=self.issuer,
                options={
                    "require": [
                        "exp",
                        "iat",
                        "iss",
                        "sub",
                        "token_use",
                        "client_id",
                    ],
                },
            )

            if claims["token_use"] != "access":
                raise AuthenticationError(
                    "Only access tokens are accepted"
                )

            if claims["client_id"] != self.client_id:
                raise AuthenticationError(
                    "Invalid application client"
                )

            subject = claims["sub"]

            if not isinstance(subject, str) or not subject.strip():
                raise AuthenticationError(
                    "Invalid token subject"
                )

            return AuthenticatedIdentity(
                subject=subject,
                issuer=claims["iss"],
            )

        except PyJWKClientConnectionError as exc:
            raise AuthenticationUnavailableError(
                "Signing keys unavailable"
            ) from exc

        except (InvalidTokenError, PyJWKClientError) as exc:
            raise AuthenticationError(
                "Invalid authentication token"
            ) from exc
