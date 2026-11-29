
from uuid import UUID

import pytest

from finagent.domain.user import User, UserRole


TEST_ISSUER = "https://identity.example.com/test"


def test_register_customer():
    user = User.register_customer(
        identity_subject="synthetic-user-001",
        identity_issuer=TEST_ISSUER,
    )

    assert isinstance(user.id, UUID)
    assert user.role == UserRole.CUSTOMER
    assert user.is_active is True
    assert user.identity_subject == "synthetic-user-001"
    assert user.created_at.utcoffset().total_seconds() == 0


def test_users_have_different_ids():
    user1 = User.register_customer(
        "synthetic-user-001", TEST_ISSUER
    )
    user2 = User.register_customer(
        "synthetic-user-002", TEST_ISSUER
    )

    assert user1.id != user2.id


@pytest.mark.parametrize(
    "subject, issuer",
    [
        ("", TEST_ISSUER),
        ("   ", TEST_ISSUER),
        ("synthetic-user-001", ""),
    ],
)
def test_invalid_identity(subject, issuer):
    with pytest.raises(ValueError):
        User.register_customer(subject, issuer)
