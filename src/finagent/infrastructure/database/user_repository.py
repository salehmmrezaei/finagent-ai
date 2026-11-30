
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from finagent.domain.user import User
from finagent.infrastructure.database.models import UserModel


class SQLAlchemyUserRepository:

    def __init__(self, session: Session):
        self.session = session

    @staticmethod
    def _to_domain(model: UserModel) -> User:
        return User(
            id=model.id,
            identity_subject=model.identity_subject,
            identity_issuer=model.identity_issuer,
            role=model.role,
            is_active=model.is_active,
            created_at=model.created_at,
        )

    def get_by_id(self, user_id: UUID) -> User | None:
        model = self.session.get(UserModel, user_id)

        return self._to_domain(model) if model else None

    def get_by_identity(
        self,
        issuer: str,
        subject: str,
    ) -> User | None:

        statement = select(UserModel).where(
            UserModel.identity_issuer == issuer,
            UserModel.identity_subject == subject,
        )

        model = self.session.scalars(
            statement
        ).one_or_none()

        return self._to_domain(model) if model else None

    def get_or_create(self, user: User) -> User:

        statement = (
            insert(UserModel)
            .values(
                id=user.id,
                identity_subject=user.identity_subject,
                identity_issuer=user.identity_issuer,
                role=user.role,
                is_active=user.is_active,
                created_at=user.created_at,
            )
            .on_conflict_do_nothing(
                constraint="uq_users_external_identity"
            )
        )

        self.session.execute(statement)

        persisted_user = self.get_by_identity(
            issuer=user.identity_issuer,
            subject=user.identity_subject,
        )

        if persisted_user is None:
            raise RuntimeError("Unable to persist user")

        return persisted_user
