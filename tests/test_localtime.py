from datetime import datetime, timedelta, timezone

import pytest

import localtime
from conftest import click
from store import add_session, add_subject, list_sessions


def test_uses_the_browsers_time_zone():
    assert localtime.now_in("Asia/Tokyo").utcoffset() == timedelta(hours=9)


@pytest.mark.parametrize("name", [None, "", "Not/AZone"])
def test_falls_back_to_this_computers_time_zone(name):
    assert localtime.now_in(name).utcoffset() == datetime.now().astimezone().utcoffset()


@pytest.fixture
def user_day(monkeypatch):
    """The user's date differs from the server's."""
    moment = datetime.now(timezone.utc) + timedelta(days=1)
    monkeypatch.setattr(localtime, "now", lambda: moment)
    return moment.date()


def test_dashboard_uses_the_users_day(conn, open_page, user_day):
    add_session(conn, add_subject(conn, "Maths", 10), user_day, 80)
    assert open_page("dashboard").metric[0].value == "1h 20m"


def test_log_uses_the_users_day(conn, open_page, user_day):
    add_subject(conn, "Maths", 10)
    at = open_page("log")
    at.radio(key="mode").set_value("Type minutes").run()
    click(at, "save")
    assert list_sessions(conn)[0].day == user_day
