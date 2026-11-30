
from datetime import datetime, timezone
from types import SimpleNamespace

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from finagent.infrastructure.auth.cognito import (
    AuthenticationError,
    CognitoTokenVerifier,
)


ISSUER = (
    "https://cognito-idp.eu-south-1.amazonaws.com/"
    "eu-south-1_TestPool"
)

CLIENT_ID = "test-client-id"
SUBJECT = "synthetic-customer-001"


@pytest.fixture
def private_key():
    return rsa.generate_private_key(
        public_exponent=65537,
        key_size=2048,
    )


@pytest.fixture
def verifier(private_key, monkeypatch):
    verifier = CognitoTokenVerifier(
        issuer=ISSUER,
        client_id=CLIENT_ID,
    )

    monkeypatch.setattr(
        verifier.jwks_client,
        "get_signing_key",
        lambda kid: SimpleNamespace(
            key=private_key.public_key()
        ),
    )

    return verifier


def create_token(private_key, **overrides):
    now = int(datetime.now(timezone.utc).timestamp())

    claims = {
        "sub": SUBJECT,
        "iss": ISSUER,
        "client_id": CLIENT_ID,
        "token_use": "access",
        "iat": now,
        "exp": now + 300,
    }

    claims.update(overrides)

    return jwt.encode(
        claims,
        private_key,
        algorithm="RS256",
        headers={"kid": "test-key"},
    )


def test_valid_access_token(verifier, private_key):
    token = create_token(private_key)

    identity = verifier.verify(token)

    assert identity.subject == SUBJECT
    assert identity.issuer == ISSUER


@pytest.mark.parametrize(
    "overrides",
    [
        {"exp": 1},
        {"iss": "https://untrusted.example.com"},
        {"client_id": "wrong-client"},
        {"token_use": "id"},
        {"sub": ""},
        {"aud": "another-api"},
    ],
)
def test_invalid_claims(
    verifier,
    private_key,
    overrides,
):
    token = create_token(
        private_key,
        **overrides,
    )

    with pytest.raises(AuthenticationError):
        verifier.verify(token)


def test_invalid_signature(verifier):
    another_key = rsa.generate_private_key(
        public_exponent=65537,
        key_size=2048,
    )

    token = create_token(another_key)

    with pytest.raises(AuthenticationError):
        verifier.verify(token)


def test_malformed_token(verifier):
    with pytest.raises(AuthenticationError):
        verifier.verify("invalid-token")
