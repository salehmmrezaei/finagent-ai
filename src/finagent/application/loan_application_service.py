
from dataclasses import replace
from typing import Protocol
from uuid import UUID

from finagent.application.conversation_service import (
    ConversationRepository,
    ConversationNotFoundError,
    ConversationClosedError,
)
from finagent.domain.loan_application import (
    InvalidApplicationDataError,
    LoanApplication,
)
from finagent.domain.loan_workflow import (
    WorkflowAssessment,
    assess_workflow,
)
from finagent.domain.user import User, UserRole


class ApplicationNotFoundError(Exception):
    pass


class ApplicationAccessDeniedError(Exception):
    pass


class ApplicationRevisionConflictError(Exception):
    pass


class LoanApplicationRepository(Protocol):

    def add(self, application: LoanApplication) -> None:
        ...

    def get_owned(
        self,
        application_id: UUID,
        customer_id: UUID,
    ) -> LoanApplication | None:
        ...

    def get_by_conversation(
        self,
        conversation_id: UUID,
        customer_id: UUID,
    ) -> LoanApplication | None:
        ...

    def save(
        self,
        application: LoanApplication,
        expected_revision: int,
    ) -> None:
        ...


class LoanApplicationService:

    def __init__(
        self,
        repository: LoanApplicationRepository,
        conversation_repository: ConversationRepository,
    ):
        self.repository = repository
        self.conversation_repository = conversation_repository

    @staticmethod
    def _require_customer(user: User) -> None:
        if not user.is_active or user.role != UserRole.CUSTOMER:
            raise ApplicationAccessDeniedError(
                "Active customer account required"
            )

    @staticmethod
    def _check_revision(
        application: LoanApplication,
        expected_revision: int,
    ) -> None:

        if application.revision != expected_revision:
            raise ApplicationRevisionConflictError(
                "Application revision has changed"
            )

    def create_application(
        self,
        user: User,
        conversation_id: UUID,
    ) -> LoanApplication:

        self._require_customer(user)

        conversation = self.conversation_repository.get_owned(
            conversation_id=conversation_id,
            customer_id=user.id,
            for_update=True,
        )

        if conversation is None:
            raise ConversationNotFoundError(
                "Conversation not found"
            )

        existing = self.repository.get_by_conversation(
            conversation_id=conversation.id,
            customer_id=user.id,
        )

        if existing is not None:
            return existing

        if not conversation.is_open:
            raise ConversationClosedError(
                "Conversation is closed"
            )

        application = LoanApplication.create(
            customer_id=user.id,
            conversation_id=conversation.id,
        )

        self.repository.add(application)

        return application

    def get_application(
        self,
        user: User,
        application_id: UUID,
    ) -> LoanApplication:

        self._require_customer(user)

        application = self.repository.get_owned(
            application_id=application_id,
            customer_id=user.id,
        )

        if application is None:
            raise ApplicationNotFoundError(
                "Application not found"
            )

        return application

    def get_by_conversation(
        self,
        user: User,
        conversation_id: UUID,
    ) -> LoanApplication:

        self._require_customer(user)

        application = self.repository.get_by_conversation(
            conversation_id=conversation_id,
            customer_id=user.id,
        )

        if application is None:
            raise ApplicationNotFoundError(
                "Application not found"
            )

        return application

    def _save_change(
        self,
        original: LoanApplication,
        updated: LoanApplication,
    ) -> LoanApplication:

        if updated != original:
            self.repository.save(
                application=updated,
                expected_revision=original.revision,
            )

        return updated

    def activate(
        self,
        user: User,
        application_id: UUID,
        expected_revision: int,
    ) -> LoanApplication:

        application = self.get_application(
            user, application_id
        )

        self._check_revision(
            application, expected_revision
        )

        updated = application.activate()

        return self._save_change(application, updated)

    def update_details(
        self,
        user: User,
        application_id: UUID,
        expected_revision: int,
        changes: dict,
    ) -> LoanApplication:

        application = self.get_application(
            user, application_id
        )

        self._check_revision(
            application, expected_revision
        )

        allowed_fields = {
            "requested_amount_minor",
            "employment_type",
            "monthly_income_minor",
            "income_basis",
        }

        if not changes or changes.keys() - allowed_fields:
            raise InvalidApplicationDataError(
                "Invalid application detail fields"
            )

        changes = dict(changes)

        # A changed income amount requires a new basis
        # declaration unless the basis is supplied explicitly.
        if (
            "monthly_income_minor" in changes
            and changes["monthly_income_minor"]
            != application.details.monthly_income_minor
            and "income_basis" not in changes
        ):
            changes["income_basis"] = None

        details = replace(
            application.details,
            **changes,
        )

        updated = application.update_details(details)

        return self._save_change(application, updated)

    def withdraw(
        self,
        user: User,
        application_id: UUID,
        expected_revision: int,
    ) -> LoanApplication:

        application = self.get_application(
            user, application_id
        )

        self._check_revision(
            application, expected_revision
        )

        updated = application.withdraw()

        return self._save_change(application, updated)

    def get_requirements(
        self,
        user: User,
        application_id: UUID,
    ) -> WorkflowAssessment:

        application = self.get_application(
            user, application_id
        )

        return assess_workflow(application)
