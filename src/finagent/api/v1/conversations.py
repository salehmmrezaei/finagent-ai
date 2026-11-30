
from contextlib import contextmanager
from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from finagent.api.dependencies import (
    get_current_identity,
    get_db,
)
from finagent.application.conversation_service import (
    ConversationAccessDeniedError,
    ConversationClosedError,
    ConversationNotFoundError,
    ConversationService,
    MessageConflictError,
)
from finagent.application.user_service import (
    InactiveUserError,
    UserNotFoundError,
    UserService,
)
from finagent.domain.conversation import ConversationStatus
from finagent.domain.message import (
    InvalidMessageError,
    MAX_MESSAGE_LENGTH,
    MessageSender,
)
from finagent.infrastructure.auth.cognito import (
    AuthenticatedIdentity,
)
from finagent.infrastructure.database.conversation_repository import (
    SQLAlchemyConversationRepository,
)
from finagent.infrastructure.database.user_repository import (
    SQLAlchemyUserRepository,
)


router = APIRouter(
    prefix="/conversations",
    tags=["Conversations"],
)


class ConversationResponse(BaseModel):
    id: UUID
    customer_id: UUID
    status: ConversationStatus
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class MessageRequest(BaseModel):
    client_message_id: UUID

    content: str = Field(
        min_length=1,
        max_length=MAX_MESSAGE_LENGTH,
    )

    model_config = ConfigDict(extra="forbid")


class MessageResponse(BaseModel):
    id: UUID
    conversation_id: UUID
    client_message_id: UUID
    sequence: int
    sender: MessageSender
    content: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class MessagePage(BaseModel):
    messages: list[MessageResponse]
    next_after: int | None = None


Identity = Annotated[
    AuthenticatedIdentity,
    Depends(get_current_identity),
]

DatabaseSession = Annotated[
    Session,
    Depends(get_db),
]


@contextmanager
def communication_transaction(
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

            service = ConversationService(
                SQLAlchemyConversationRepository(db)
            )

            yield service, user

    except UserNotFoundError:
        raise HTTPException(
            status_code=404,
            detail="User not registered",
        )

    except (
        InactiveUserError,
        ConversationAccessDeniedError,
    ):
        raise HTTPException(
            status_code=403,
            detail="Active customer account required",
        )

    except ConversationNotFoundError:
        raise HTTPException(
            status_code=404,
            detail="Conversation not found",
        )

    except (ConversationClosedError, MessageConflictError) as exc:
        raise HTTPException(
            status_code=409,
            detail=str(exc),
        )

    except InvalidMessageError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        )


@router.post(
    "",
    response_model=ConversationResponse,
    status_code=201,
)
def create_conversation(
    identity: Identity,
    db: DatabaseSession,
) -> ConversationResponse:

    with communication_transaction(db, identity) as (
        service,
        user,
    ):
        conversation = service.create_conversation(user)

        response = ConversationResponse.model_validate(
            conversation
        )

    return response


@router.post(
    "/{conversation_id}/messages",
    response_model=MessageResponse,
)
def send_message(
    conversation_id: UUID,
    request: MessageRequest,
    identity: Identity,
    db: DatabaseSession,
) -> MessageResponse:

    with communication_transaction(db, identity) as (
        service,
        user,
    ):
        message = service.send_message(
            user=user,
            conversation_id=conversation_id,
            client_message_id=request.client_message_id,
            content=request.content,
        )

        response = MessageResponse.model_validate(message)

    return response


@router.get(
    "/{conversation_id}/messages",
    response_model=MessagePage,
)
def get_messages(
    conversation_id: UUID,
    identity: Identity,
    db: DatabaseSession,
    after_sequence: Annotated[
        int, Query(ge=0)
    ] = 0,
    limit: Annotated[
        int, Query(ge=1, le=100)
    ] = 50,
) -> MessagePage:

    with communication_transaction(db, identity) as (
        service,
        user,
    ):
        messages = service.get_messages(
            user=user,
            conversation_id=conversation_id,
            after_sequence=after_sequence,
            limit=limit + 1,
        )

        has_more = len(messages) > limit
        page = messages[:limit]

        response = MessagePage(
            messages=[
                MessageResponse.model_validate(message)
                for message in page
            ],
            next_after=(
                page[-1].sequence
                if has_more
                else None
            ),
        )

    return response


@router.post(
    "/{conversation_id}/close",
    response_model=ConversationResponse,
)
def close_conversation(
    conversation_id: UUID,
    identity: Identity,
    db: DatabaseSession,
) -> ConversationResponse:

    with communication_transaction(db, identity) as (
        service,
        user,
    ):
        conversation = service.close_conversation(
            user=user,
            conversation_id=conversation_id,
        )

        response = ConversationResponse.model_validate(
            conversation
        )

    return response
