
from typing import Protocol

from finagent.domain.user import User


class UserRepository(Protocol):

    def get_by_identity(
        self,
        issuer: str,
        subject: str,
    ) -> User | None:
        ...

    def get_or_create(self, user: User) -> User:
        ...


class InactiveUserError(Exception):
    pass


class UserNotFoundError(Exception):
    pass


class UserService:

    def __init__(self, repository: UserRepository):
        self.repository = repository

    def get_or_register_customer(
        self,
        identity_subject: str,
        identity_issuer: str,
    ) -> User:

        user = self.repository.get_by_identity(
            issuer=identity_issuer,
            subject=identity_subject,
        )

        if user is None:
            candidate = User.register_customer(
                identity_subject=identity_subject,
                identity_issuer=identity_issuer,
            )

            user = self.repository.get_or_create(candidate)

        if not user.is_active:
            raise InactiveUserError("User account is inactive")

        return user

    def get_existing_user(
        self,
        identity_subject: str,
        identity_issuer: str,
    ) -> User:

        user = self.repository.get_by_identity(
            issuer=identity_issuer,
            subject=identity_subject,
        )

        if user is None:
            raise UserNotFoundError("User not registered")

        if not user.is_active:
            raise InactiveUserError("User account is inactive")

        return user
