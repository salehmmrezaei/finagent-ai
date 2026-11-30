
from uuid import uuid4

import pytest

from finagent.domain.conversation import (
    Conversation,
    ConversationStatus,
)
from finagent.domain.message import (
    InvalidMessageError,
    MAX_MESSAGE_LENGTH,
    Message,
    MessageSender,
)


def test_conversation_lifecycle():
    conversation = Conversation.create(uuid4())

    assert conversation.is_open
    assert conversation.status == ConversationStatus.OPEN

    closed = conversation.close()

    assert closed.id == conversation.id
    assert closed.status == ConversationStatus.CLOSED
    assert not closed.is_open
    assert conversation.is_open


def test_create_customer_message():
    conversation_id = uuid4()
    client_message_id = uuid4()

    message = Message.from_customer(
        conversation_id=conversation_id,
        client_message_id=client_message_id,
        sequence=1,
        content="Vorrei richiedere un prestito.",
    )

    assert message.conversation_id == conversation_id
    assert message.client_message_id == client_message_id
    assert message.sender == MessageSender.CUSTOMER
    assert message.sequence == 1


@pytest.mark.parametrize(
    "content",
    [
        "",
        "   ",
        "a" * (MAX_MESSAGE_LENGTH + 1),
        "\x00",
    ],
)
def test_invalid_message_content(content):
    with pytest.raises(InvalidMessageError):

        Message.from_customer(
            conversation_id=uuid4(),
            client_message_id=uuid4(),
            sequence=1,
            content=content,
        )


def test_invalid_sequence():
    with pytest.raises(InvalidMessageError):

        Message.from_customer(
            conversation_id=uuid4(),
            client_message_id=uuid4(),
            sequence=0,
            content="Hello",
        )
