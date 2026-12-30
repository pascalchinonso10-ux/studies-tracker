"""Each person must only ever reach their own data."""

import sqlite3
from datetime import date, datetime, timezone
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

import account
import store
from conftest import click

D = date(2026, 12, 29)
T0 = datetime(2026, 12, 29, 12, 0, tzinfo=timezone.utc)
MAIN = str(Path(__file__).parent.parent / "main.py")


@pytest.fixture
def two(conn):
    a, b = store.connect("ann"), store.connect("ben")
    yield a, b
    a.close()
    b.close()


def test_same_subject_name_allowed_for_different_people(two):
    a, b = two
    store.add_subject(a, "Maths", 5)
    assert store.list_subjects(b, include_archived=True) == []
    store.add_subject(b, "Maths", 2)
    assert [s.goal_hours for s in store.list_subjects(a)] == [5]


def test_cannot_touch_someone_elses_data(two):
    a, b = two
    subject = store.add_subject(a, "Maths", 5)
    session = store.add_session(a, subject, D, 50, "mine")
    own = store.add_subject(b, "Biology", 1)

    store.update_subject(b, subject, "Hacked", 0)
    store.set_archived(b, subject, True)
    store.delete_session(b, session)
    with pytest.raises(ValueError):
        store.update_session(b, session, own, D, 1, "hacked")
    with pytest.raises(ValueError):
        store.add_session(b, subject, D, 10)
    with pytest.raises(ValueError):
        store.start_timer(b, subject, T0)

    [s] = store.list_subjects(a)
    assert (s.name, s.goal_hours) == ("Maths", 5)
    [x] = store.list_sessions(a)
    assert (x.minutes, x.note) == (50, "mine")
    assert store.list_sessions(b) == [] and store.get_timer(b) is None


def test_cannot_move_own_session_to_someone_elses_subject(two):
    a, b = two
    theirs = store.add_subject(a, "Maths", 5)
    own = store.add_subject(b, "Biology", 1)
    session = store.add_session(b, own, D, 10)
    with pytest.raises(ValueError):
        store.update_session(b, session, theirs, D, 10, "")
    assert store.list_sessions(b)[0].subject == "Biology"


def test_timers_are_separate(two):
    a, b = two
    store.start_timer(a, store.add_subject(a, "Maths", 5), T0)
    assert store.get_timer(b) is None
    store.start_timer(b, store.add_subject(b, "Maths", 5), T0)
    store.stop_timer(b, T0)
    assert store.get_timer(a) is not None


def test_delete_everything_is_only_yours(two):
    a, b = two
    for db in two:
        subject = store.add_subject(db, "Maths", 5)
        store.add_session(db, subject, D, 10)
        store.start_timer(db, subject, T0)
    store.delete_everything(b)
    assert store.list_subjects(b, include_archived=True) == []
    assert store.list_sessions(b) == [] and store.get_timer(b) is None
    assert len(store.list_sessions(a)) == 1 and store.get_timer(a)


def test_limits(conn, monkeypatch):
    monkeypatch.setattr(store, "MAX_SUBJECTS", 1)
    monkeypatch.setattr(store, "MAX_SESSIONS", 1)
    subject = store.add_subject(conn, "Maths", 5)
    store.add_session(conn, subject, D, 10)
    with pytest.raises(ValueError):
        store.add_subject(conn, "Biology", 5)
    with pytest.raises(ValueError):
        store.add_session(conn, subject, D, 10)
    with pytest.raises(ValueError):
        store.update_subject(conn, subject, "x" * 81, 5)
    with pytest.raises(ValueError):
        store.start_timer(conn, subject, T0, "x" * 501)


def test_old_local_file_is_upgraded_with_a_backup(tmp_path, monkeypatch):
    path = tmp_path / "old.db"
    old = sqlite3.connect(path)
    old.executescript("""
        CREATE TABLE subjects (id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE COLLATE NOCASE,
            goal_hours REAL NOT NULL CHECK (goal_hours >= 0), archived INTEGER NOT NULL DEFAULT 0);
        CREATE TABLE sessions (id INTEGER PRIMARY KEY, subject_id INTEGER NOT NULL REFERENCES subjects(id),
            day TEXT NOT NULL, minutes INTEGER NOT NULL CHECK (minutes >= 1), note TEXT NOT NULL DEFAULT '');
        CREATE TABLE timer (id INTEGER PRIMARY KEY CHECK (id = 1), subject_id INTEGER NOT NULL
            REFERENCES subjects(id), started_at TEXT NOT NULL, note TEXT NOT NULL DEFAULT '');
        INSERT INTO subjects VALUES (1, 'Maths', 5, 0), (3, 'French', 1.5, 1);
        INSERT INTO sessions VALUES (7, 1, '2026-12-29', 50, 'algebra'), (8, 3, '2026-12-28', 20, '');
        INSERT INTO timer VALUES (1, 1, '2026-12-29T12:00:00+00:00', 'live');
    """)
    old.close()
    monkeypatch.setenv("STUDY_DB", str(path))
    for _ in range(2):  # opening it again must not upgrade twice
        db = store.connect()
        assert [(s.id, s.name, s.archived) for s in store.list_subjects(db, True)] == [
            (3, "French", True), (1, "Maths", False)]
        assert [(s.id, s.subject, s.day, s.minutes, s.note) for s in store.list_sessions(db)] == [
            (7, "Maths", D, 50, "algebra"), (8, "French", date(2026, 12, 28), 20, "")]
        assert store.get_timer(db) == store.Timer(1, T0, "live")
        db.close()
        store.forget_engines()
    backup = sqlite3.connect(tmp_path / "old.before-accounts.db")
    assert backup.execute("SELECT count(*) FROM sessions").fetchone() == (2,)
    backup.close()


@pytest.mark.parametrize("secrets,address,expected", [
    ({}, "localhost", "local"),
    ({}, "127.0.0.1", "local"),
    ({}, None, "closed"),
    ({}, "0.0.0.0", "closed"),
    ({"database": {"url": "PASTE-HERE"}}, "localhost", "local"),
    ({"auth": {"client_id": "x"}}, "localhost", "closed"),
    ({"auth": {"client_id": "x"}, "database": {"url": "PASTE-HERE"}}, None, "closed"),
    ({"auth": {"client_id": "x"}, "database": {"url": "postgresql://u:p@h/db"}}, None, "online"),
])
def test_mode(secrets, address, expected):
    assert account.choose_mode(secrets, address) == expected


@pytest.fixture
def online(conn, monkeypatch, tmp_path):
    """Online mode with the database swapped for a test file; returns a way to switch person."""
    monkeypatch.setattr(account, "mode", lambda: "online")
    monkeypatch.setattr(account, "database_url", lambda: None)
    return lambda who: monkeypatch.setattr(account, "signed_in_id", lambda: who)


def test_pages_show_only_the_signed_in_persons_data(two, open_page, online):
    store.add_subject(two[0], "Secret subject", 5)
    online("ben")
    assert open_page("log").info[0].value == "Add a subject on the Subjects page to start logging."
    online("ann")
    assert open_page("log").selectbox(key="subject").options == ["Secret subject"]


def test_pages_refuse_signed_out_visitors(online):
    online(None)
    with pytest.raises(PermissionError):
        account.connect()


def test_signed_out_visitor_sees_only_sign_in(online):
    online(None)
    at = AppTest.from_file(MAIN, default_timeout=30).run()
    assert not at.exception
    assert at.title[0].value == "Study tracker"
    assert [b.key for b in at.button] == ["sign_in"]


def test_closed_app_shows_nothing(conn, monkeypatch):
    monkeypatch.setattr(account, "mode", lambda: "closed")
    at = AppTest.from_file(MAIN, default_timeout=30).run()
    assert not at.exception
    assert len(at.error) == 1 and not at.button and not at.title


def test_delete_my_data_needs_confirming(two, open_page, online):
    store.add_subject(two[0], "Maths", 5)
    online("ann")
    at = open_page("account")
    assert at.button(key="delete_all").disabled
    at.checkbox(key="confirm_delete").check().run()
    click(at, "delete_all")
    assert store.list_subjects(two[0]) == []
    assert at.success[0].value == "Everything you had stored has been deleted."


def test_privacy_page_opens(open_page):
    assert open_page("privacy").title[0].value == "Privacy"


def test_saving_an_edit_to_a_deleted_session_explains(conn, open_page):
    session = store.add_session(conn, store.add_subject(conn, "Maths", 5), date.today(), 50)
    at = open_page("log")
    click(at, f"edit_{session}")
    store.delete_session(conn, session)
    click(at, f"edit_save_{session}")
    assert at.error[0].value == "That session no longer exists."
