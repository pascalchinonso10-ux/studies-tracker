import pytest

from conftest import click
from store import add_subject, list_subjects


@pytest.fixture
def maths(conn):
    return add_subject(conn, "Maths", 5)


def test_add(conn, open_page):
    at = open_page("subjects")
    at.text_input(key="new_name").set_value("Maths")
    at.number_input(key="new_goal").set_value(5.0)
    click(at, "add")
    [s] = list_subjects(conn)
    assert (s.name, s.goal_hours) == ("Maths", 5)


def test_duplicate_shows_error(conn, open_page, maths):
    at = open_page("subjects")
    at.text_input(key="new_name").set_value("maths")
    click(at, "add")
    assert len(at.error) == 1
    assert len(list_subjects(conn)) == 1


def test_edit(conn, open_page, maths):
    at = open_page("subjects")
    click(at, f"edit_{maths}")
    at.number_input(key=f"goal_{maths}").set_value(3.0)
    click(at, f"save_{maths}")
    assert list_subjects(conn)[0].goal_hours == 3


def test_archive_and_restore(conn, open_page, maths):
    at = open_page("subjects")
    click(at, f"archive_{maths}")
    assert list_subjects(conn) == []
    click(at, f"restore_{maths}")
    assert [s.id for s in list_subjects(conn)] == [maths]
