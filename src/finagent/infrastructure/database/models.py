from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    ForeignKey,
    Text,
)

from finagent.domain.conversation import ConversationStatus
from finagent.domain.message import (
    MAX_MESSAGE_LENGTH,
    MessageSender,
)
from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum as SAEnum,
    String,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from finagent.domain.user import UserRole
from finagent.infrastructure.database.base import Base


class UserModel(Base):
    __tablename__ = "users"

    __table_args__ = (
        UniqueConstraint(
            "identity_issuer",
            "identity_subject",
            name="uq_users_external_identity",
        ),
    )

    id: Mapped[UUID] = mapped_column(
        Uuid,
        primary_key=True,
    )

    identity_subject: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    identity_issuer: Mapped[str] = mapped_column(
        String(512),
        nullable=False,
    )

    role: Mapped[UserRole] = mapped_column(
        SAEnum(
            UserRole,
            name="user_role",
            native_enum=False,
            create_constraint=True,
            values_callable=lambda enum: [
                member.value for member in enum
            ],
        ),
        nullable=False,
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )


class ConversationModel(Base):
    __tablename__ = "conversations"

    id: Mapped[UUID] = mapped_column(
        Uuid,
        primary_key=True,
    )

    customer_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("users.id"),
        nullable=False,
        index=True,
    )

    status: Mapped[ConversationStatus] = mapped_column(
        SAEnum(
            ConversationStatus,
            name="conversation_status",
            native_enum=False,
            create_constraint=True,
            values_callable=lambda enum: [
                member.value for member in enum
            ],
        ),
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )


class MessageModel(Base):
    __tablename__ = "messages"

    __table_args__ = (
        UniqueConstraint(
            "conversation_id",
            "client_message_id",
            name="uq_messages_client_id",
        ),
        UniqueConstraint(
            "conversation_id",
            "sequence",
            name="uq_messages_sequence",
        ),
        CheckConstraint(
            "sequence > 0",
            name="ck_messages_positive_sequence",
        ),
        CheckConstraint(
            f"char_length(content) BETWEEN 1 AND {MAX_MESSAGE_LENGTH}",
            name="ck_messages_content_length",
        ),
    )

    id: Mapped[UUID] = mapped_column(
        Uuid,
        primary_key=True,
    )

    conversation_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("conversations.id"),
        nullable=False,
    )

    client_message_id: Mapped[UUID] = mapped_column(
        Uuid,
        nullable=False,
    )

    sequence: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
    )

    sender: Mapped[MessageSender] = mapped_column(
        SAEnum(
            MessageSender,
            name="message_sender",
            native_enum=False,
            create_constraint=True,
            values_callable=lambda enum: [
                member.value for member in enum
            ],
        ),
        nullable=False,
    )

    content: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )
