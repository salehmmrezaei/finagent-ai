
from dataclasses import replace
from uuid import uuid4

import pytest

from finagent.domain.loan_application import (
    ApplicationDetails,
    ApplicationStatus,
    EmploymentType,
    IncomeBasis,
    InvalidApplicationDataError,
    InvalidApplicationTransitionError,
    LoanApplication,
)


@pytest.fixture
def application():
    return LoanApplication.create(
        uuid4(),
        uuid4(),
    )


def test_create_application(application):

    assert application.status == ApplicationStatus.DRAFT
    assert application.revision == 0
    assert application.details.requested_amount_minor is None
    assert application.created_at == application.updated_at


def test_activate(application):

    active = application.activate()

    assert active.id == application.id
    assert active.status == ApplicationStatus.ACTIVE
    assert active.revision == 1
    assert application.status == ApplicationStatus.DRAFT


def test_update_and_correct_details(application):

    active = application.activate()

    first = active.update_details(
        ApplicationDetails(
            requested_amount_minor=1_500_000,
            employment_type=EmploymentType.PERMANENT,
        )
    )

    corrected = first.update_details(
        replace(
            first.details,
            requested_amount_minor=2_000_000,
        )
    )

    assert corrected.details.requested_amount_minor == 2_000_000
    assert corrected.details.employment_type == EmploymentType.PERMANENT
    assert corrected.revision == 3

    assert first.details.requested_amount_minor == 1_500_000

    assert corrected.update_details(
        corrected.details
    ) is corrected


def test_invalid_transitions(application):

    with pytest.raises(InvalidApplicationTransitionError):
        application.update_details(
            ApplicationDetails()
        )

    active = application.activate()

    with pytest.raises(InvalidApplicationTransitionError):
        active.activate()

    withdrawn = active.withdraw()

    with pytest.raises(InvalidApplicationTransitionError):
        withdrawn.activate()

    with pytest.raises(InvalidApplicationTransitionError):
        withdrawn.update_details(
            ApplicationDetails()
        )


@pytest.mark.parametrize(
    "activate",
    [False, True],
)
def test_withdraw(application, activate):

    original = (
        application.activate()
        if activate
        else application
    )

    withdrawn = original.withdraw()

    assert withdrawn.status == ApplicationStatus.WITHDRAWN
    assert withdrawn.revision == original.revision + 1

    assert withdrawn.withdraw() is withdrawn


@pytest.mark.parametrize(
    "values",
    [
        {"requested_amount_minor": 0},
        {"requested_amount_minor": -1},
        {"requested_amount_minor": 150.5},
        {"requested_amount_minor": True},
        {"monthly_income_minor": -1},
        {"currency": "USD"},
        {"income_basis": IncomeBasis.NET},
        {"employment_type": "invalid"},
        {"requested_amount_minor": 2**63},
        {"monthly_income_minor": 2**63},
    ],
)
def test_invalid_details(values):
    

    with pytest.raises(InvalidApplicationDataError):
        ApplicationDetails(**values)


def test_zero_income_is_not_missing():

    details = ApplicationDetails(
        monthly_income_minor=0,
        income_basis=IncomeBasis.NET,
    )

    assert details.monthly_income_minor == 0
