
from uuid import uuid4

from finagent.domain.loan_application import (
    ApplicationDetails,
    EmploymentType,
    IncomeBasis,
    LoanApplication,
)

from finagent.domain.loan_workflow import (
    NextAction,
    assess_workflow,
)


def new_application():
    return LoanApplication.create(
        uuid4(),
        uuid4(),
    )


def test_draft_requires_activation():

    result = assess_workflow(new_application())

    assert result.next_action == NextAction.ACTIVATE


def test_missing_information():

    app = new_application().activate()

    result = assess_workflow(app)

    assert result.next_action == NextAction.COLLECT_INFORMATION
    assert len(result.missing_information) == 4
    assert result.revision == app.revision


def test_income_basis_is_not_invented():

    app = new_application().activate().update_details(
        ApplicationDetails(
            requested_amount_minor=1_500_000,
            employment_type=EmploymentType.PERMANENT,
            monthly_income_minor=185_000,
        )
    )

    result = assess_workflow(app)

    assert result.missing_information == (
        "income_basis",
    )

    assert result.next_action == NextAction.COLLECT_INFORMATION


def test_complete_declarations_still_require_documents():

    app = new_application().activate().update_details(
        ApplicationDetails(
            requested_amount_minor=1_500_000,
            employment_type=EmploymentType.UNEMPLOYED,
            monthly_income_minor=0,
            income_basis=IncomeBasis.NET,
        )
    )

    result = assess_workflow(app)

    assert result.missing_information == ()

    assert (
        result.next_action
        == NextAction.DOCUMENT_WORKFLOW_REQUIRED
    )


def test_withdrawn_has_no_next_action():

    app = new_application().withdraw()

    result = assess_workflow(app)

    assert result.next_action == NextAction.NONE
