from datetime import date, datetime, timedelta

import pytest

from conftest import click
from store import add_session, add_subject, get_timer, list_sessions, set_archived, start_timer


def button_keys(at):
    return {b.key for b in at.button}


@pytest.fixture
def maths(conn):
    return add_subject(conn, "Maths", 5)


def test_no_subjects(conn, open_page):
    at = open_page("log")
    assert at.info[0].value == "Add a subject on the Subjects page to start logging."


def test_manual_save(conn, open_page, maths):
    at = open_page("log")
    at.radio(key="mode").set_value("Type minutes").run()
    at.number_input(key="minutes").set_value(45)
    at.text_input(key="note").set_value("algebra")
    click(at, "save")
    [s] = list_sessions(conn)
    assert (s.subject_id, s.day, s.minutes, s.note) == (maths, date.today(), 45, "algebra")
    assert at.text_input(key="note").value == ""


def test_timer_survives_refresh(conn, open_page, maths):
    click(open_page("log"), "start")
    at = open_page("log")
    assert "stop" in button_keys(at) and "start" not in button_keys(at)
    click(at, "stop")
    assert len(list_sessions(conn)) == 1
    assert get_timer(conn) is None


def test_long_timer_warns(conn, open_page, maths):
    start_timer(conn, maths, datetime.now().astimezone() - timedelta(hours=13))
    at = open_page("log")
    click(at, "stop")
    assert list_sessions(conn)[0].minutes == 780
    assert at.warning[0].value == (
        "That session was over 12 hours. Edit it below if you forgot to stop the timer."
    )


def test_edit_keeps_archived_subject(conn, open_page, maths):
    add_subject(conn, "Biology", 3)
    x = add_session(conn, maths, date.today(), 50)
    set_archived(conn, maths, True)
    at = open_page("log")
    click(at, f"edit_{x}")
    at.number_input(key=f"edit_minutes_{x}").set_value(20)
    click(at, f"edit_save_{x}")
    [s] = list_sessions(conn)
    assert (s.subject_id, s.minutes) == (maths, 20)


def test_delete(conn, open_page, maths):
    x = add_session(conn, maths, date.today(), 50)
    click(open_page("log"), f"delete_{x}")
    assert list_sessions(conn) == []


def test_edit_session_longer_than_a_day(conn, open_page, maths):
    x = add_session(conn, maths, date.today(), 2000)
    at = open_page("log")
    click(at, f"edit_{x}")
    assert at.number_input(key=f"edit_minutes_{x}").value == 2000


def test_page_left_open_overnight_saves_to_today(conn, open_page, maths):
    yesterday = date.today() - timedelta(days=1)
    at = open_page("log")
    at.radio(key="mode").set_value("Type minutes").run()
    at.date_input(key="day").set_value(yesterday)
    at.session_state["form_date"] = yesterday  # the form was drawn yesterday
    click(at, "save")
    assert list_sessions(conn)[0].day == date.today()


def test_chosen_past_date_is_kept(conn, open_page, maths):
    yesterday = date.today() - timedelta(days=1)
    at = open_page("log")
    at.radio(key="mode").set_value("Type minutes").run()
    at.date_input(key="day").set_value(yesterday).run()
    click(at, "save")
    assert list_sessions(conn)[0].day == yesterday
