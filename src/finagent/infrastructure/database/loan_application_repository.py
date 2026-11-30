
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from finagent.application.loan_application_service import (
    ApplicationRevisionConflictError,
)
from finagent.domain.loan_application import (
    ApplicationDetails,
    LoanApplication,
)
from finagent.infrastructure.database.models import (
    LoanApplicationModel,
)


class SQLAlchemyLoanApplicationRepository:

    def __init__(self, session: Session):
        self.session = session

    @staticmethod
    def _to_domain(
        model: LoanApplicationModel,
    ) -> LoanApplication:

        return LoanApplication(
            id=model.id,
            customer_id=model.customer_id,
            conversation_id=model.conversation_id,
            status=model.status,
            details=ApplicationDetails(
                requested_amount_minor=model.requested_amount_minor,
                employment_type=model.employment_type,
                monthly_income_minor=model.monthly_income_minor,
                income_basis=model.income_basis,
                currency=model.currency,
            ),
            revision=model.revision,
            created_at=model.created_at,
            updated_at=model.updated_at,
        )

    @staticmethod
    def _mutable_values(
        application: LoanApplication,
    ) -> dict:

        return {
            "status": application.status,
            "requested_amount_minor":
                application.details.requested_amount_minor,
            "employment_type":
                application.details.employment_type,
            "monthly_income_minor":
                application.details.monthly_income_minor,
            "income_basis": application.details.income_basis,
            "currency": application.details.currency,
            "revision": application.revision,
            "updated_at": application.updated_at,
        }

    def add(self, application: LoanApplication) -> None:

        model = LoanApplicationModel(
            id=application.id,
            customer_id=application.customer_id,
            conversation_id=application.conversation_id,
            created_at=application.created_at,
            **self._mutable_values(application),
        )

        self.session.add(model)
        self.session.flush()

    def get_owned(
        self,
        application_id: UUID,
        customer_id: UUID,
    ) -> LoanApplication | None:

        statement = select(LoanApplicationModel).where(
            LoanApplicationModel.id == application_id,
            LoanApplicationModel.customer_id == customer_id,
        )

        model = self.session.scalars(
            statement
        ).one_or_none()

        return self._to_domain(model) if model else None

    def get_by_conversation(
        self,
        conversation_id: UUID,
        customer_id: UUID,
    ) -> LoanApplication | None:

        statement = select(LoanApplicationModel).where(
            LoanApplicationModel.conversation_id == conversation_id,
            LoanApplicationModel.customer_id == customer_id,
        )

        model = self.session.scalars(
            statement
        ).one_or_none()

        return self._to_domain(model) if model else None

    def save(
        self,
        application: LoanApplication,
        expected_revision: int,
    ) -> None:

        if application.revision != expected_revision + 1:
            raise ValueError(
                "Invalid application revision increment"
            )

        statement = (
            update(LoanApplicationModel)
            .where(
                LoanApplicationModel.id == application.id,
                LoanApplicationModel.customer_id
                    == application.customer_id,
                LoanApplicationModel.revision
                    == expected_revision,
            )
            .values(
                **self._mutable_values(application)
            )
            .returning(LoanApplicationModel.id)
        )

        updated_id = self.session.execute(
            statement
        ).scalar_one_or_none()

        if updated_id is None:
            raise ApplicationRevisionConflictError(
                "Application revision has changed"
            )
