
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from threading import Barrier
from uuid import UUID, uuid4

import pytest
from sqlalchemy.exc import IntegrityError

from finagent.application.loan_application_service import (
    ApplicationRevisionConflictError,
)
from finagent.application.user_service import UserService
from finagent.domain.loan_application import LoanApplication
from finagent.infrastructure.database.loan_application_repository import (
    SQLAlchemyLoanApplicationRepository,
)
from finagent.infrastructure.database.user_repository import (
    SQLAlchemyUserRepository,
)


def create_conversation(client):

    response = client.post("/api/v1/conversations")
    assert response.status_code == 201

    return response.json()


def create_application(client):

    conversation = create_conversation(client)

    response = client.post(
        f"/api/v1/conversations/{conversation['id']}/applications"
    )

    assert response.status_code == 200

    return response.json()


def activate_application(client, application):

    response = client.post(
        f"/api/v1/applications/{application['id']}/activate",
        json={
            "expected_revision": application["revision"],
        },
    )

    assert response.status_code == 200

    return response.json()


def test_application_lifecycle(api):

    client, _ = api

    application = create_application(client)

    path = f"/api/v1/applications/{application['id']}"

    assert application["status"] == "draft"
    assert application["revision"] == 0

    conversation_path = (
        f"/api/v1/conversations/"
        f"{application['conversation_id']}/applications"
    )

    duplicate = client.post(conversation_path)

    assert duplicate.status_code == 200
    assert duplicate.json()["id"] == application["id"]

    lookup = client.get(conversation_path)

    assert lookup.status_code == 200
    assert lookup.json()["id"] == application["id"]

    premature = client.patch(
        f"{path}/details",
        json={
            "expected_revision": 0,
            "requested_amount_minor": 1_500_000,
        },
    )

    assert premature.status_code == 409

    active = activate_application(client, application)

    assert active["status"] == "active"
    assert active["revision"] == 1

    update = client.patch(
        f"{path}/details",
        json={
            "expected_revision": 1,
            "requested_amount_minor": 1_500_000,
            "employment_type": "permanent",
            "monthly_income_minor": 185_000,
        },
    )

    assert update.status_code == 200
    assert update.json()["revision"] == 2

    requirements = client.get(f"{path}/requirements")

    assert requirements.status_code == 200

    assert requirements.json()["missing_information"] == [
        "income_basis"
    ]

    completed = client.patch(
        f"{path}/details",
        json={
            "expected_revision": 2,
            "income_basis": "net",
        },
    )

    assert completed.status_code == 200
    assert completed.json()["revision"] == 3

    requirements = client.get(f"{path}/requirements")

    assert requirements.json()["missing_information"] == []
    assert (
        requirements.json()["next_action"]
        == "document_workflow_required"
    )

    assert completed.json()["status"] == "active"

    corrected = client.patch(
        f"{path}/details",
        json={
            "expected_revision": 3,
            "requested_amount_minor": 2_000_000,
        },
    )

    assert corrected.status_code == 200
    assert corrected.json()["revision"] == 4

    details = corrected.json()["details"]

    assert details["requested_amount_minor"] == 2_000_000
    assert details["employment_type"] == "permanent"
    assert details["monthly_income_minor"] == 185_000
    assert details["income_basis"] == "net"

    stale = client.patch(
        f"{path}/details",
        json={
            "expected_revision": 3,
            "requested_amount_minor": 500_000,
        },
    )

    assert stale.status_code == 409
    assert stale.json()["detail"]["code"] == "revision_conflict"

    persisted = client.get(path).json()

    assert persisted["revision"] == 4
    assert (
        persisted["details"]["requested_amount_minor"]
        == 2_000_000
    )

    withdrawn = client.post(
        f"{path}/withdraw",
        json={"expected_revision": 4},
    )

    assert withdrawn.status_code == 200
    assert withdrawn.json()["status"] == "withdrawn"
    assert withdrawn.json()["revision"] == 5

    rejected = client.patch(
        f"{path}/details",
        json={
            "expected_revision": 5,
            "requested_amount_minor": 100_000,
        },
    )

    assert rejected.status_code == 409


def test_application_customer_isolation(api):

    client, identity = api

    application = create_application(client)

    identity["subject"] = str(uuid4())

    assert client.post("/api/v1/users/me").status_code == 200

    path = f"/api/v1/applications/{application['id']}"

    conversation_path = (
        f"/api/v1/conversations/"
        f"{application['conversation_id']}/applications"
    )

    assert client.get(path).status_code == 404

    assert client.get(
        f"{path}/requirements"
    ).status_code == 404

    assert client.get(conversation_path).status_code == 404
    assert client.post(conversation_path).status_code == 404

    assert client.post(
        f"{path}/activate",
        json={"expected_revision": 0},
    ).status_code == 404

    assert client.patch(
        f"{path}/details",
        json={
            "expected_revision": 0,
            "requested_amount_minor": 100_000,
        },
    ).status_code == 404

    assert client.post(
        f"{path}/withdraw",
        json={"expected_revision": 0},
    ).status_code == 404


def test_invalid_details_and_income_correction(api):

    client, _ = api

    application = activate_application(
        client, create_application(client)
    )

    path = f"/api/v1/applications/{application['id']}/details"

    invalid_requests = [
        {"requested_amount_minor": -100},
        {"requested_amount_minor": True},
        {"requested_amount_minor": 10.5},
        {"requested_amount_minor": 2**63},
        {"employment_type": "invalid"},
        {"status": "active"},
        {"customer_id": str(uuid4())},
        {"income_basis": "net"},
        {},
    ]

    for payload in invalid_requests:

        response = client.patch(
            path,
            json={
                "expected_revision": 1,
                **payload,
            },
        )

        assert response.status_code == 422

    valid = client.patch(
        path,
        json={
            "expected_revision": 1,
            "monthly_income_minor": 185_000,
            "income_basis": "net",
        },
    )

    assert valid.status_code == 200
    assert valid.json()["revision"] == 2

    corrected = client.patch(
        path,
        json={
            "expected_revision": 2,
            "monthly_income_minor": 200_000,
        },
    )

    assert corrected.status_code == 200
    assert corrected.json()["details"]["income_basis"] is None

    repeated = client.patch(
        path,
        json={
            "expected_revision": 3,
            "monthly_income_minor": 200_000,
        },
    )

    assert repeated.status_code == 200
    assert repeated.json()["revision"] == 3


def test_closed_conversation_cannot_originate_application(api):

    client, _ = api

    conversation = create_conversation(client)

    path = f"/api/v1/conversations/{conversation['id']}"

    assert client.post(f"{path}/close").status_code == 200

    assert client.post(
        f"{path}/applications"
    ).status_code == 409


def test_concurrent_application_updates(
    api,
    test_session_factory,
):
    client, _ = api

    application = activate_application(
        client, create_application(client)
    )

    application_id = UUID(application["id"])
    customer_id = UUID(application["customer_id"])

    barrier = Barrier(2, timeout=10)

    def writer(amount):

        try:
            with test_session_factory.begin() as db:

                repository = (
                    SQLAlchemyLoanApplicationRepository(db)
                )

                original = repository.get_owned(
                    application_id,
                    customer_id,
                )

                assert original is not None
                assert original.revision == 1

                updated = original.update_details(
                    replace(
                        original.details,
                        requested_amount_minor=amount,
                    )
                )

                # Both writers read the same revision
                # before either attempts its update.
                barrier.wait()

                repository.save(
                    updated,
                    expected_revision=original.revision,
                )

            return "success"

        except ApplicationRevisionConflictError:
            return "conflict"

    with ThreadPoolExecutor(max_workers=2) as executor:

        results = list(
            executor.map(
                writer,
                [1_500_000, 2_000_000],
            )
        )

    assert sorted(results) == ["conflict", "success"]

    persisted = client.get(
        f"/api/v1/applications/{application_id}"
    ).json()

    assert persisted["revision"] == 2

    assert persisted["details"]["requested_amount_minor"] in (
        1_500_000,
        2_000_000,
    )


def test_database_rejects_mismatched_conversation_owner(
    api,
    test_session_factory,
):
    client, _ = api

    conversation = create_conversation(client)

    with pytest.raises(IntegrityError):

        with test_session_factory.begin() as db:

            user_service = UserService(
                SQLAlchemyUserRepository(db)
            )

            another_customer = (
                user_service.get_or_register_customer(
                    identity_subject=str(uuid4()),
                    identity_issuer="https://identity.example.com/test",
                )
            )

            invalid = LoanApplication.create(
                customer_id=another_customer.id,
                conversation_id=UUID(conversation["id"]),
            )

            repository = (
                SQLAlchemyLoanApplicationRepository(db)
            )

            repository.add(invalid)
