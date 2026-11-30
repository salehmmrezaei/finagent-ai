
from contextlib import contextmanager
from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from finagent.api.dependencies import (
    get_current_identity,
    get_db,
)
from finagent.application.conversation_service import (
    ConversationClosedError,
    ConversationNotFoundError,
)
from finagent.application.loan_application_service import (
    ApplicationAccessDeniedError,
    ApplicationNotFoundError,
    ApplicationRevisionConflictError,
    LoanApplicationService,
)
from finagent.application.user_service import (
    InactiveUserError,
    UserNotFoundError,
    UserService,
)
from finagent.domain.loan_application import (
    MAX_BIGINT,
    ApplicationStatus,
    EmploymentType,
    IncomeBasis,
    InvalidApplicationDataError,
    InvalidApplicationTransitionError,
)
from finagent.domain.loan_workflow import NextAction
from finagent.infrastructure.auth.cognito import (
    AuthenticatedIdentity,
)
from finagent.infrastructure.database.conversation_repository import (
    SQLAlchemyConversationRepository,
)
from finagent.infrastructure.database.loan_application_repository import (
    SQLAlchemyLoanApplicationRepository,
)
from finagent.infrastructure.database.user_repository import (
    SQLAlchemyUserRepository,
)


router = APIRouter(tags=["Loan Applications"])


class RevisionRequest(BaseModel):
    expected_revision: int = Field(
        ge=0,
        le=MAX_BIGINT,
        strict=True,
    )

    model_config = ConfigDict(extra="forbid")


class DetailsPatch(RevisionRequest):

    requested_amount_minor: int | None = Field(
        default=None,
        gt=0,
        le=MAX_BIGINT,
        strict=True,
    )

    employment_type: EmploymentType | None = None

    monthly_income_minor: int | None = Field(
        default=None,
        ge=0,
        le=MAX_BIGINT,
        strict=True,
    )

    income_basis: IncomeBasis | None = None


class ApplicationDetailsResponse(BaseModel):
    requested_amount_minor: int | None
    employment_type: EmploymentType | None
    monthly_income_minor: int | None
    income_basis: IncomeBasis | None
    currency: str

    model_config = ConfigDict(from_attributes=True)


class ApplicationResponse(BaseModel):
    id: UUID
    customer_id: UUID
    conversation_id: UUID
    status: ApplicationStatus
    details: ApplicationDetailsResponse
    revision: int
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class RequirementsResponse(BaseModel):
    application_id: UUID
    revision: int
    missing_information: tuple[str, ...]
    next_action: NextAction

    model_config = ConfigDict(from_attributes=True)


Identity = Annotated[
    AuthenticatedIdentity,
    Depends(get_current_identity),
]

DatabaseSession = Annotated[
    Session,
    Depends(get_db),
]


@contextmanager
def application_transaction(
    db: Session,
    identity: AuthenticatedIdentity,
):
    try:
        with db.begin():

            user_service = UserService(
                SQLAlchemyUserRepository(db)
            )

            user = user_service.get_existing_user(
                identity_subject=identity.subject,
                identity_issuer=identity.issuer,
            )

            service = LoanApplicationService(
                repository=SQLAlchemyLoanApplicationRepository(db),
                conversation_repository=SQLAlchemyConversationRepository(db),
            )

            yield service, user

    except UserNotFoundError:
        raise HTTPException(
            status_code=404,
            detail="User not registered",
        )

    except (
        InactiveUserError,
        ApplicationAccessDeniedError,
    ):
        raise HTTPException(
            status_code=403,
            detail="Active customer account required",
        )

    except (
        ApplicationNotFoundError,
        ConversationNotFoundError,
    ) as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc),
        )

    except ApplicationRevisionConflictError as exc:
        raise HTTPException(
            status_code=409,
            detail={
                "code": "revision_conflict",
                "message": str(exc),
            },
        )

    except (
        InvalidApplicationTransitionError,
        ConversationClosedError,
    ) as exc:
        raise HTTPException(
            status_code=409,
            detail=str(exc),
        )

    except InvalidApplicationDataError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        )


@router.post(
    "/conversations/{conversation_id}/applications",
    response_model=ApplicationResponse,
)
def create_application(
    conversation_id: UUID,
    identity: Identity,
    db: DatabaseSession,
) -> ApplicationResponse:

    with application_transaction(db, identity) as (
        service, user
    ):
        application = service.create_application(
            user, conversation_id
        )

        return ApplicationResponse.model_validate(
            application
        )


@router.get(
    "/conversations/{conversation_id}/applications",
    response_model=ApplicationResponse,
)
def get_conversation_application(
    conversation_id: UUID,
    identity: Identity,
    db: DatabaseSession,
) -> ApplicationResponse:

    with application_transaction(db, identity) as (
        service, user
    ):
        application = service.get_by_conversation(
            user, conversation_id
        )

        return ApplicationResponse.model_validate(
            application
        )


@router.get(
    "/applications/{application_id}",
    response_model=ApplicationResponse,
)
def get_application(
    application_id: UUID,
    identity: Identity,
    db: DatabaseSession,
) -> ApplicationResponse:

    with application_transaction(db, identity) as (
        service, user
    ):
        application = service.get_application(
            user, application_id
        )

        return ApplicationResponse.model_validate(
            application
        )


@router.post(
    "/applications/{application_id}/activate",
    response_model=ApplicationResponse,
)
def activate_application(
    application_id: UUID,
    request: RevisionRequest,
    identity: Identity,
    db: DatabaseSession,
) -> ApplicationResponse:

    with application_transaction(db, identity) as (
        service, user
    ):
        application = service.activate(
            user=user,
            application_id=application_id,
            expected_revision=request.expected_revision,
        )

        return ApplicationResponse.model_validate(
            application
        )


@router.patch(
    "/applications/{application_id}/details",
    response_model=ApplicationResponse,
)
def update_application_details(
    application_id: UUID,
    request: DetailsPatch,
    identity: Identity,
    db: DatabaseSession,
) -> ApplicationResponse:

    changes = request.model_dump(
        exclude_unset=True,
        exclude={"expected_revision"},
    )

    with application_transaction(db, identity) as (
        service, user
    ):
        application = service.update_details(
            user=user,
            application_id=application_id,
            expected_revision=request.expected_revision,
            changes=changes,
        )

        return ApplicationResponse.model_validate(
            application
        )


@router.get(
    "/applications/{application_id}/requirements",
    response_model=RequirementsResponse,
)
def get_application_requirements(
    application_id: UUID,
    identity: Identity,
    db: DatabaseSession,
) -> RequirementsResponse:

    with application_transaction(db, identity) as (
        service, user
    ):
        assessment = service.get_requirements(
            user, application_id
        )

        return RequirementsResponse.model_validate(
            assessment
        )


@router.post(
    "/applications/{application_id}/withdraw",
    response_model=ApplicationResponse,
)
def withdraw_application(
    application_id: UUID,
    request: RevisionRequest,
    identity: Identity,
    db: DatabaseSession,
) -> ApplicationResponse:

    with application_transaction(db, identity) as (
        service, user
    ):
        application = service.withdraw(
            user=user,
            application_id=application_id,
            expected_revision=request.expected_revision,
        )

        return ApplicationResponse.model_validate(
            application
        )
