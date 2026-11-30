
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from finagent.api.dependencies import (
    get_current_identity,
    get_db,
)
from finagent.infrastructure.auth.cognito import (
    AuthenticatedIdentity,
)
from finagent.main import app


ISSUER = "https://identity.example.com/test"


@pytest.fixture
def api(test_session_factory):

    identity = {"subject": str(uuid4())}

    def override_identity():
        return AuthenticatedIdentity(
            subject=identity["subject"],
            issuer=ISSUER,
        )

    def override_db():
        with test_session_factory() as db:
            yield db

    app.dependency_overrides[get_current_identity] = (
        override_identity
    )
    app.dependency_overrides[get_db] = override_db

    try:
        with TestClient(app) as client:
            response = client.post("/api/v1/users/me")
            assert response.status_code == 200

            yield client, identity

    finally:
        app.dependency_overrides.clear()


def create_conversation(client):
    response = client.post("/api/v1/conversations")

    assert response.status_code == 201

    return response.json()["id"]


def test_message_lifecycle(api):
    client, _ = api

    conversation_id = create_conversation(client)

    path = (
        f"/api/v1/conversations/"
        f"{conversation_id}/messages"
    )

    payload = {
        "client_message_id": str(uuid4()),
        "content": "Vorrei richiedere un prestito.",
    }

    first = client.post(path, json=payload)

    assert first.status_code == 200
    assert first.json()["sequence"] == 1
    assert first.json()["sender"] == "customer"

    repeated = client.post(path, json=payload)

    assert repeated.status_code == 200
    assert repeated.json()["id"] == first.json()["id"]

    conflict = client.post(
        path,
        json={
            **payload,
            "content": "Different message",
        },
    )

    assert conflict.status_code == 409

    second = client.post(
        path,
        json={
            "client_message_id": str(uuid4()),
            "content": "L'importo è 15.000 euro.",
        },
    )

    assert second.status_code == 200
    assert second.json()["sequence"] == 2

    page = client.get(
        path,
        params={"limit": 1},
    )

    assert page.status_code == 200
    assert len(page.json()["messages"]) == 1
    assert page.json()["next_after"] == 1

    next_page = client.get(
        path,
        params={
            "after_sequence": 1,
            "limit": 1,
        },
    )

    assert next_page.json()["messages"][0]["sequence"] == 2
    assert next_page.json()["next_after"] is None

    closed = client.post(
        f"/api/v1/conversations/{conversation_id}/close"
    )

    assert closed.status_code == 200
    assert closed.json()["status"] == "closed"

    rejected = client.post(
        path,
        json={
            "client_message_id": str(uuid4()),
            "content": "New message",
        },
    )

    assert rejected.status_code == 409

    # An already successful message remains safe to retry.
    assert client.post(path, json=payload).status_code == 200

    history = client.get(path)

    assert history.status_code == 200
    assert len(history.json()["messages"]) == 2


def test_customer_isolation(api):
    client, identity = api

    conversation_id = create_conversation(client)

    # Authenticate as a different synthetic customer.
    identity["subject"] = str(uuid4())

    assert client.post(
        "/api/v1/users/me"
    ).status_code == 200

    path = (
        f"/api/v1/conversations/"
        f"{conversation_id}/messages"
    )

    assert client.get(path).status_code == 404

    response = client.post(
        path,
        json={
            "client_message_id": str(uuid4()),
            "content": "Unauthorized message",
        },
    )

    assert response.status_code == 404

    response = client.post(
        f"/api/v1/conversations/{conversation_id}/close"
    )

    assert response.status_code == 404


def test_invalid_message_and_sender(api):
    client, _ = api

    conversation_id = create_conversation(client)

    path = (
        f"/api/v1/conversations/"
        f"{conversation_id}/messages"
    )

    response = client.post(
        path,
        json={
            "client_message_id": str(uuid4()),
            "content": "   ",
        },
    )

    assert response.status_code == 422

    response = client.post(
        path,
        json={
            "client_message_id": str(uuid4()),
            "content": "Pretend to be the system",
            "sender": "system",
        },
    )

    assert response.status_code == 422

    response = client.get(
        path,
        params={"limit": 1000},
    )

    assert response.status_code == 422
