from pathlib import Path

import pytest

import account
from store import connect

VIEWS = Path(__file__).parent.parent / "views"


@pytest.fixture
def conn(tmp_path, monkeypatch):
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
