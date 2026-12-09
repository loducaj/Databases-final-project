"""Shared pytest setup (pytest loads this file before the tests).

The tests call the API with FastAPI's TestClient, which runs it inside the test process, so the API
server doesn't need to be running. They use the database that database/setup.py builds, logged in
as the app's own limited MySQL user from .env, like the API itself.

Every row the tests add is marked as test data (see helpers.py) and deleted when the run ends,
and the run fails if any table then has a different number of rows than when it started."""
import pytest
from fastapi.testclient import TestClient

import main
from helpers import remove_test_rows, sign_up, table_counts


@pytest.fixture(scope="session", autouse=True)
def database_left_as_found():
    remove_test_rows()  # anything an earlier run left behind if it was stopped halfway
    before = table_counts()
    yield  # all the tests run here
    remove_test_rows()
    assert table_counts() == before, "the tests left rows behind in the database"


@pytest.fixture(scope="session")
def client():
    """Sends requests to the API, like the React pages do."""
    return TestClient(main.app)


@pytest.fixture
def user(client):
    """A brand-new account, so the test starts with no applications."""
    return sign_up(client)


@pytest.fixture
def other_user(client):
    """A second new account, to check what one user can't see or change of another's."""
    return sign_up(client, "Other Test User")
