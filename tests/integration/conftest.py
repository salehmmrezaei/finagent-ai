import os
from uuid import uuid4
from fastapi.testclient import TestClient
from finagent.api.dependencies import (
    get_current_identity,
    get_db,
)
from finagent.infrastructure.auth.cognito import (
    AuthenticatedIdentity,
)
from finagent.main import app
import pytest
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker


@pytest.fixture(scope="session")
def test_session_factory():

    database_url = os.getenv("TEST_DATABASE_URL")

    if not database_url:
        pytest.fail(
            "TEST_DATABASE_URL must be configured"
        )

    url = make_url(database_url)

    if (
        url.get_backend_name() != "postgresql"
        or url.database != "finagent_test"
        or url.host not in ("127.0.0.1", "localhost")
        or url.port != 5433
    ):
        pytest.fail(
            "Integration tests require the isolated "
            "local finagent_test database"
        )

    engine = create_engine(
        database_url,
        pool_pre_ping=True,
    )

    factory = sessionmaker(
        bind=engine,
        autoflush=False,
        expire_on_commit=False,
    )

    yield factory

    engine.dispose()


@pytest.fixture
def session(test_session_factory):
    with test_session_factory() as db:
        try:
            yield db
        finally:
            db.rollback()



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
