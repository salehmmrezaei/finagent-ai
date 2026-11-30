
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from finagent.domain.conversation import Conversation
from finagent.domain.message import Message
from finagent.infrastructure.database.models import (
    ConversationModel,
    MessageModel,
)


class SQLAlchemyConversationRepository:

    def __init__(self, session: Session):
        self.session = session

    @staticmethod
    def _to_conversation(
        model: ConversationModel,
    ) -> Conversation:

        return Conversation(
            id=model.id,
            customer_id=model.customer_id,
            status=model.status,
            created_at=model.created_at,
        )

    @staticmethod
    def _to_message(model: MessageModel) -> Message:

        return Message(
            id=model.id,
            conversation_id=model.conversation_id,
            client_message_id=model.client_message_id,
            sequence=model.sequence,
            sender=model.sender,
            content=model.content,
            created_at=model.created_at,
        )

    def add_conversation(
        self,
        conversation: Conversation,
    ) -> None:

        model = ConversationModel(
            id=conversation.id,
            customer_id=conversation.customer_id,
            status=conversation.status,
            created_at=conversation.created_at,
        )

        self.session.add(model)
        self.session.flush()

    def get_owned(
        self,
        conversation_id: UUID,
        customer_id: UUID,
        for_update: bool = False,
    ) -> Conversation | None:

        statement = select(ConversationModel).where(
            ConversationModel.id == conversation_id,
            ConversationModel.customer_id == customer_id,
        )

        if for_update:
            statement = statement.with_for_update()

        model = self.session.scalars(
            statement
        ).one_or_none()

        if model is None:
            return None

        return self._to_conversation(model)

    def update_conversation(
        self,
        conversation: Conversation,
    ) -> None:

        self.session.execute(
            update(ConversationModel)
            .where(
                ConversationModel.id == conversation.id,
                ConversationModel.customer_id
                == conversation.customer_id,
            )
            .values(status=conversation.status)
        )

    def get_message_by_client_id(
        self,
        conversation_id: UUID,
        client_message_id: UUID,
    ) -> Message | None:

        statement = select(MessageModel).where(
            MessageModel.conversation_id == conversation_id,
            MessageModel.client_message_id == client_message_id,
        )

        model = self.session.scalars(
            statement
        ).one_or_none()

        if model is None:
            return None

        return self._to_message(model)

    def next_sequence(
        self,
        conversation_id: UUID,
    ) -> int:

        statement = select(
            func.coalesce(
                func.max(MessageModel.sequence),
                0,
            )
        ).where(
            MessageModel.conversation_id == conversation_id,
        )

        last_sequence = self.session.execute(
            statement
        ).scalar_one()

        return last_sequence + 1

    def add_message(self, message: Message) -> None:

        model = MessageModel(
            id=message.id,
            conversation_id=message.conversation_id,
            client_message_id=message.client_message_id,
            sequence=message.sequence,
            sender=message.sender,
            content=message.content,
            created_at=message.created_at,
        )

        self.session.add(model)
        self.session.flush()

    def list_messages(
        self,
        conversation_id: UUID,
        after_sequence: int,
        limit: int,
    ) -> list[Message]:

        statement = (
            select(MessageModel)
            .where(
                MessageModel.conversation_id
                == conversation_id,
                MessageModel.sequence > after_sequence,
            )
            .order_by(MessageModel.sequence.asc())
            .limit(limit)
        )

        models = self.session.scalars(statement).all()

        return [
            self._to_message(model)
            for model in models
        ]
