
from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from finagent.api.dependencies import (
    get_current_identity,
    get_db,
)
from finagent.application.user_service import (
    InactiveUserError,
    UserNotFoundError,
    UserService,
)
from finagent.domain.user import UserRole
from finagent.infrastructure.auth.cognito import (
    AuthenticatedIdentity,
)
from finagent.infrastructure.database.user_repository import (
    SQLAlchemyUserRepository,
)


router = APIRouter(
    prefix="/users",
    tags=["Users"],
)


class UserResponse(BaseModel):
    id: UUID
    role: UserRole
    is_active: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


@router.post("/me", response_model=UserResponse)
def provision_current_user(
    identity: Annotated[
        AuthenticatedIdentity,
        Depends(get_current_identity),
    ],
    db: Annotated[Session, Depends(get_db)],
) -> UserResponse:

    service = UserService(
        SQLAlchemyUserRepository(db)
    )

    try:
        with db.begin():
            user = service.get_or_register_customer(
                identity_subject=identity.subject,
                identity_issuer=identity.issuer,
            )

    except InactiveUserError:
        raise HTTPException(
            status_code=403,
            detail="User account is inactive",
        )

    return UserResponse.model_validate(user)


@router.get("/me", response_model=UserResponse)
def get_current_user(
    identity: Annotated[
        AuthenticatedIdentity,
        Depends(get_current_identity),
    ],
    db: Annotated[Session, Depends(get_db)],
) -> UserResponse:

    service = UserService(
        SQLAlchemyUserRepository(db)
    )

    try:
        user = service.get_existing_user(
            identity_subject=identity.subject,
            identity_issuer=identity.issuer,
        )

    except UserNotFoundError:
        raise HTTPException(
            status_code=404,
            detail="User not registered",
        )

    except InactiveUserError:
        raise HTTPException(
            status_code=403,
            detail="User account is inactive",
        )

    return UserResponse.model_validate(user)
