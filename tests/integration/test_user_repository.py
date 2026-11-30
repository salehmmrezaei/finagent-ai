
from uuid import uuid4

import pytest
from sqlalchemy import update

from finagent.application.user_service import (
    InactiveUserError,
    UserService,
)
from finagent.domain.user import User, UserRole
from finagent.infrastructure.database.models import UserModel
from finagent.infrastructure.database.user_repository import (
    SQLAlchemyUserRepository,
)


ISSUER = "https://identity.example.com/test"


@pytest.fixture
def repository(session):
    return SQLAlchemyUserRepository(session)


@pytest.fixture
def service(repository):
    return UserService(repository)


def test_customer_persists_across_sessions(
    test_session_factory,
):
    subject = str(uuid4())

    with test_session_factory.begin() as db:
        service = UserService(
            SQLAlchemyUserRepository(db)
        )

        user = service.get_or_register_customer(
            subject, ISSUER
        )

    with test_session_factory() as db:
        service = UserService(
            SQLAlchemyUserRepository(db)
        )

        persisted = service.get_existing_user(
            subject, ISSUER
        )

        assert persisted.id == user.id
        assert persisted.role == UserRole.CUSTOMER


def test_same_identity_returns_same_user(service):
    subject = str(uuid4())

    first = service.get_or_register_customer(
        subject, ISSUER
    )

    second = service.get_or_register_customer(
        subject, ISSUER
    )

    assert first.id == second.id


def test_different_issuers(service):
    subject = str(uuid4())

    first = service.get_or_register_customer(
        subject, ISSUER
    )

    second = service.get_or_register_customer(
        subject,
        "https://another.example.com",
    )

    assert first.id != second.id


def test_inactive_user_is_denied(service, session):
    subject = str(uuid4())

    user = service.get_or_register_customer(
        subject, ISSUER
    )

    session.execute(
        update(UserModel)
        .where(UserModel.id == user.id)
        .values(is_active=False)
    )

    with pytest.raises(InactiveUserError):
        service.get_existing_user(subject, ISSUER)


def test_duplicate_insert_is_safe(repository):
    subject = str(uuid4())

    first = repository.get_or_create(
        User.register_customer(subject, ISSUER)
    )

    second = repository.get_or_create(
        User.register_customer(subject, ISSUER)
    )

    assert first.id == second.id
