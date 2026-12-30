import os
import uuid
from pathlib import Path

import pytest
import sqlalchemy as sa

import account
import store
from store import connect

VIEWS = Path(__file__).parent.parent / "views"


@pytest.fixture(scope="session")
def postgres():
    """Set STUDY_TEST_URL to run the storage tests on Postgres, in a schema of their own."""
    url = os.environ.get("STUDY_TEST_URL")
    if not url:
        yield None
        return
    schema = f"study_test_{uuid.uuid4().hex[:8]}"
    engine = store._postgres(url, schema)
    yield engine
    with engine.begin() as c:
        c.execute(sa.schema.DropSchema(schema, cascade=True))


@pytest.fixture
def conn(tmp_path, monkeypatch, postgres):
    if postgres:
        with postgres.begin() as c:
            for table in reversed(store._meta.sorted_tables):
                c.execute(table.delete())
        monkeypatch.setattr(store, "_sqlite", lambda path: postgres)
    monkeypatch.setenv("STUDY_DB", str(tmp_path / "test.db"))
    monkeypatch.setattr(account, "mode", lambda: "local")
    connection = connect()
    yield connection
    connection.close()


@pytest.fixture
def open_page(conn):
    """Run a page as a fresh browser session would, failing on any crash."""
    from streamlit.testing.v1 import AppTest

    def _open(name):
        at = AppTest.from_file(str(VIEWS / f"{name}.py"), default_timeout=30).run()
        assert not at.exception
        return at

    return _open


def click(at, key):
    at.button(key=key).click().run()
    assert not at.exception
