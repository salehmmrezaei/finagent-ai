
from dataclasses import dataclass
from enum import Enum

from finagent.domain.loan_application import (
    ApplicationStatus,
    LoanApplication,
)


class NextAction(str, Enum):
    ACTIVATE = "activate"
    COLLECT_INFORMATION = "collect_information"
    DOCUMENT_WORKFLOW_REQUIRED = "document_workflow_required"
    NONE = "none"


@dataclass(frozen=True)
class WorkflowAssessment:
    application_id: str
    revision: int
    missing_information: tuple[str, ...]
    next_action: NextAction


def assess_workflow(
    application: LoanApplication,
) -> WorkflowAssessment:

    details = application.details

    missing = tuple(
        name
        for name in (
            "requested_amount_minor",
            "employment_type",
            "monthly_income_minor",
            "income_basis",
        )
        if getattr(details, name) is None
    )

    if application.status == ApplicationStatus.WITHDRAWN:

        action = NextAction.NONE

    elif application.status == ApplicationStatus.DRAFT:

        action = NextAction.ACTIVATE

    elif application.status == ApplicationStatus.ACTIVE:

        action = (
            NextAction.COLLECT_INFORMATION
            if missing
            else NextAction.DOCUMENT_WORKFLOW_REQUIRED
        )

    else:
        raise ValueError("Unsupported application status")

    return WorkflowAssessment(
        application_id=str(application.id),
        revision=application.revision,
        missing_information=missing,
        next_action=action,
    )
