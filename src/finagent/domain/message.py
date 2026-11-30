
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from uuid import UUID, uuid4


MAX_MESSAGE_LENGTH = 8000


class MessageSender(str, Enum):
    CUSTOMER = "customer"
    ASSISTANT = "assistant"
    SYSTEM = "system"


class InvalidMessageError(ValueError):
    pass


@dataclass(frozen=True)
class Message:
    conversation_id: UUID
    client_message_id: UUID
    sequence: int
    sender: MessageSender
    content: str

    id: UUID = field(default_factory=uuid4)

    created_at: datetime = field(
        default_factory=lambda: datetime.now(timezone.utc)
    )

    def __post_init__(self) -> None:

        if not self.content.strip():
            raise InvalidMessageError(
                "Message content cannot be empty"
            )

        if len(self.content) > MAX_MESSAGE_LENGTH:
            raise InvalidMessageError(
                "Message exceeds maximum allowed length"
            )

        if "\x00" in self.content:
            raise InvalidMessageError(
                "Message contains invalid characters"
            )

        if self.sequence < 1:
            raise InvalidMessageError(
                "Message sequence must be positive"
            )

    @classmethod
    def from_customer(
        cls,
        conversation_id: UUID,
        client_message_id: UUID,
        sequence: int,
        content: str,
    ) -> "Message":

        return cls(
            conversation_id=conversation_id,
            client_message_id=client_message_id,
            sequence=sequence,
            sender=MessageSender.CUSTOMER,
            content=content,
        )
