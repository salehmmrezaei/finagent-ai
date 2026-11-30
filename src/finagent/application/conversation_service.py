
from typing import Protocol
from uuid import UUID

from finagent.domain.conversation import Conversation
from finagent.domain.message import Message
from finagent.domain.user import User, UserRole


class ConversationNotFoundError(Exception):
    pass


class ConversationClosedError(Exception):
    pass


class ConversationAccessDeniedError(Exception):
    pass


class MessageConflictError(Exception):
    pass


class ConversationRepository(Protocol):

    def add_conversation(
        self,
        conversation: Conversation,
    ) -> None:
        ...

    def get_owned(
        self,
        conversation_id: UUID,
        customer_id: UUID,
        for_update: bool = False,
    ) -> Conversation | None:
        ...

    def update_conversation(
        self,
        conversation: Conversation,
    ) -> None:
        ...

    def get_message_by_client_id(
        self,
        conversation_id: UUID,
        client_message_id: UUID,
    ) -> Message | None:
        ...

    def next_sequence(
        self,
        conversation_id: UUID,
    ) -> int:
        ...

    def add_message(self, message: Message) -> None:
        ...

    def list_messages(
        self,
        conversation_id: UUID,
        after_sequence: int,
        limit: int,
    ) -> list[Message]:
        ...


class ConversationService:

    def __init__(
        self,
        repository: ConversationRepository,
    ):
        self.repository = repository

    @staticmethod
    def _require_customer(user: User) -> None:
        if not user.is_active or user.role != UserRole.CUSTOMER:
            raise ConversationAccessDeniedError(
                "Active customer account required"
            )

    def _get_owned(
        self,
        user: User,
        conversation_id: UUID,
        for_update: bool = False,
    ) -> Conversation:

        self._require_customer(user)

        conversation = self.repository.get_owned(
            conversation_id=conversation_id,
            customer_id=user.id,
            for_update=for_update,
        )

        if conversation is None:
            raise ConversationNotFoundError(
                "Conversation not found"
            )

        return conversation

    def create_conversation(
        self,
        user: User,
    ) -> Conversation:

        self._require_customer(user)

        conversation = Conversation.create(
            customer_id=user.id,
        )

        self.repository.add_conversation(conversation)

        return conversation

    def send_message(
        self,
        user: User,
        conversation_id: UUID,
        client_message_id: UUID,
        content: str,
    ) -> Message:

        conversation = self._get_owned(
            user=user,
            conversation_id=conversation_id,
            for_update=True,
        )

        existing = self.repository.get_message_by_client_id(
            conversation_id=conversation.id,
            client_message_id=client_message_id,
        )

        if existing is not None:

            if existing.content != content:
                raise MessageConflictError(
                    "Message identifier already used"
                    " with different content"
                )

            return existing

        if not conversation.is_open:
            raise ConversationClosedError(
                "Conversation is closed"
            )

        sequence = self.repository.next_sequence(
            conversation.id
        )

        message = Message.from_customer(
            conversation_id=conversation.id,
            client_message_id=client_message_id,
            sequence=sequence,
            content=content,
        )

        self.repository.add_message(message)

        return message

    def get_messages(
        self,
        user: User,
        conversation_id: UUID,
        after_sequence: int = 0,
        limit: int = 50,
    ) -> list[Message]:

        conversation = self._get_owned(
            user=user,
            conversation_id=conversation_id,
        )

        return self.repository.list_messages(
            conversation_id=conversation.id,
            after_sequence=after_sequence,
            limit=limit,
        )

    def close_conversation(
        self,
        user: User,
        conversation_id: UUID,
    ) -> Conversation:

        conversation = self._get_owned(
            user=user,
            conversation_id=conversation_id,
            for_update=True,
        )

        if not conversation.is_open:
            return conversation

        closed = conversation.close()

        self.repository.update_conversation(closed)

        return closed
