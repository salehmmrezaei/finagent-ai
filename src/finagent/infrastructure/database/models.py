from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    ForeignKey,
    Text,
)
from sqlalchemy import ForeignKeyConstraint
from finagent.domain.loan_application import (
    ApplicationStatus,
    EmploymentType,
    IncomeBasis,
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
    __table_args__ = (
        UniqueConstraint(
            "id",
            "customer_id",
            name="uq_conversations_id_customer",
        ),
    )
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



class LoanApplicationModel(Base):
    __tablename__ = "loan_applications"

    __table_args__ = (
        ForeignKeyConstraint(
            ["conversation_id", "customer_id"],
            ["conversations.id", "conversations.customer_id"],
            name="fk_loan_application_conversation_owner",
        ),
        UniqueConstraint(
            "conversation_id",
            name="uq_loan_application_conversation",
        ),
        CheckConstraint(
            "requested_amount_minor > 0",
            name="ck_loan_requested_amount_positive",
        ),
        CheckConstraint(
            "monthly_income_minor >= 0",
            name="ck_loan_income_nonnegative",
        ),
        CheckConstraint(
            "monthly_income_minor IS NOT NULL "
            "OR income_basis IS NULL",
            name="ck_loan_income_basis_consistency",
        ),
        CheckConstraint(
            "currency = 'EUR'",
            name="ck_loan_currency",
        ),
        CheckConstraint(
            "revision >= 0",
            name="ck_loan_revision_nonnegative",
        ),
    )

    id: Mapped[UUID] = mapped_column(
        Uuid, primary_key=True
    )

    customer_id: Mapped[UUID] = mapped_column(
        Uuid, nullable=False, index=True
    )

    conversation_id: Mapped[UUID] = mapped_column(
        Uuid, nullable=False
    )

    status: Mapped[ApplicationStatus] = mapped_column(
        SAEnum(
            ApplicationStatus,
            name="application_status",
            native_enum=False,
            create_constraint=True,
            values_callable=lambda enum: [
                member.value for member in enum
            ],
        ),
        nullable=False,
    )

    requested_amount_minor: Mapped[int | None] = mapped_column(
        BigInteger, nullable=True
    )

    employment_type: Mapped[EmploymentType | None] = mapped_column(
        SAEnum(
            EmploymentType,
            name="employment_type",
            native_enum=False,
            create_constraint=True,
            values_callable=lambda enum: [
                member.value for member in enum
            ],
        ),
        nullable=True,
    )

    monthly_income_minor: Mapped[int | None] = mapped_column(
        BigInteger, nullable=True
    )

    income_basis: Mapped[IncomeBasis | None] = mapped_column(
        SAEnum(
            IncomeBasis,
            name="income_basis",
            native_enum=False,
            create_constraint=True,
            values_callable=lambda enum: [
                member.value for member in enum
            ],
        ),
        nullable=True,
    )

    currency: Mapped[str] = mapped_column(
        String(3), nullable=False
    )

    revision: Mapped[int] = mapped_column(
        BigInteger, nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
