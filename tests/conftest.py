import os
from uuid import uuid4

import psycopg
import pytest
from fastapi.testclient import TestClient

from panelrepair import api
from panelrepair.api import app


@pytest.fixture(scope="session")
def client():
    """The real app on a new, empty database that is removed afterwards."""
    server = os.environ.get("TEST_DATABASE_SERVER")
    if not server:
        pytest.skip("Needs PostgreSQL. Run: docker compose run --rm --build tests")
    name = f"test_{uuid4().hex}"
    with psycopg.connect(f"{server}/postgres", autocommit=True) as admin:
        admin.execute(f"CREATE DATABASE {name}")
        os.environ["DATABASE_URL"] = f"{server}/{name}"
        api.EVENTS_PER_HOUR = 10_000  # the tests create more events than a visitor would
        try:
            with TestClient(app) as test_client:
                yield test_client
        finally:
            admin.execute(f"DROP DATABASE {name} WITH (FORCE)")
