
from functools import lru_cache
from typing import Annotated, Iterator

from fastapi import Depends, HTTPException, status
from fastapi.security import (
    HTTPAuthorizationCredentials,
    HTTPBearer,
)
from sqlalchemy.orm import Session

from finagent.core.config import get_settings
from finagent.infrastructure.auth.cognito import (
    AuthenticatedIdentity,
    AuthenticationError,
    AuthenticationUnavailableError,
    CognitoTokenVerifier,
)
from finagent.infrastructure.database.session import SessionLocal


bearer_scheme = HTTPBearer(auto_error=False)


@lru_cache
def get_token_verifier() -> CognitoTokenVerifier:
    settings = get_settings()

    expected_issuer = (
        f"https://cognito-idp.{settings.aws_region}.amazonaws.com/"
        f"{settings.cognito_user_pool_id}"
    )

    if (
        not settings.cognito_user_pool_id
        or settings.cognito_issuer != expected_issuer
    ):
        raise RuntimeError("Cognito issuer configuration mismatch")

    return CognitoTokenVerifier(
        issuer=settings.cognito_issuer,
        client_id=settings.cognito_client_id,
    )


def get_current_identity(
    credentials: Annotated[
        HTTPAuthorizationCredentials | None,
        Depends(bearer_scheme),
    ],
    verifier: Annotated[
        CognitoTokenVerifier,
        Depends(get_token_verifier),
    ],
) -> AuthenticatedIdentity:

    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        return verifier.verify(credentials.credentials)

    except AuthenticationError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired access token",
            headers={"WWW-Authenticate": "Bearer"},
        )

    except AuthenticationUnavailableError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication service temporarily unavailable",
        )


def get_db() -> Iterator[Session]:
    with SessionLocal() as session:
        yield session
