
from dataclasses import dataclass, field, replace
from datetime import datetime, timezone
from enum import Enum
from uuid import UUID, uuid4


class ConversationStatus(str, Enum):
    OPEN = "open"
    CLOSED = "closed"


@dataclass(frozen=True)
class Conversation:
    customer_id: UUID

    id: UUID = field(default_factory=uuid4)

    status: ConversationStatus = ConversationStatus.OPEN

    created_at: datetime = field(
        default_factory=lambda: datetime.now(timezone.utc)
    )

    @classmethod
    def create(cls, customer_id: UUID) -> "Conversation":
        return cls(customer_id=customer_id)

    def close(self) -> "Conversation":
        return replace(
            self,
            status=ConversationStatus.CLOSED,
        )

    @property
    def is_open(self) -> bool:
        return self.status == ConversationStatus.OPEN
