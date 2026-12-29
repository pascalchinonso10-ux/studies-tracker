import pytest

from store import connect


@pytest.fixture
def conn(tmp_path, monkeypatch):
    monkeypatch.setenv("STUDY_DB", str(tmp_path / "test.db"))
    connection = connect()
    yield connection
    connection.close()
