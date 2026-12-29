from datetime import date, datetime, timedelta, timezone

import pytest

from store import (
    add_session, add_subject, connect, delete_session, get_timer, list_sessions,
    list_subjects, set_archived, start_timer, stop_timer, update_session, update_subject,
)

T0 = datetime(2026, 12, 29, 23, 50, tzinfo=timezone.utc)


def test_data_survives_reconnect(conn):
    add_subject(conn, "Maths", 5)
    other = connect()
    assert [s.name for s in list_subjects(other)] == ["Maths"]
    other.close()


@pytest.mark.parametrize("name", ["Maths", " maths ", ""])
def test_bad_subject_names_rejected(conn, name):
    add_subject(conn, "Maths", 5)
    with pytest.raises(ValueError):
        add_subject(conn, name, 1)


@pytest.mark.parametrize("first,second", [
    ("École", "école"), ("École", "E\u0301cole"), ("Maths A", "maths  a"),
])
def test_lookalike_names_rejected(conn, first, second):
    add_subject(conn, first, 5)
    with pytest.raises(ValueError):
        add_subject(conn, second, 1)


def test_subject_can_change_its_own_capitals(conn):
    sid = add_subject(conn, "maths", 5)
    update_subject(conn, sid, "Maths", 5)
    assert list_subjects(conn)[0].name == "Maths"


def test_update_subject(conn):
    sid = add_subject(conn, "Maths", 5)
    update_subject(conn, sid, "Algebra", 2.5)
    s = list_subjects(conn)[0]
    assert (s.name, s.goal_hours) == ("Algebra", 2.5)


def test_rename_to_existing_name_rejected(conn):
    add_subject(conn, "Maths", 5)
    sid = add_subject(conn, "Biology", 3)
    with pytest.raises(ValueError):
        update_subject(conn, sid, "MATHS", 3)


def test_archiving_keeps_sessions(conn):
    sid = add_subject(conn, "Maths", 5)
    add_session(conn, sid, date(2026, 12, 29), 50)
    set_archived(conn, sid, True)
    assert list_subjects(conn) == []
    assert len(list_subjects(conn, include_archived=True)) == 1
    assert list_sessions(conn)[0].minutes == 50


def test_edit_and_delete_session(conn):
    sid = add_subject(conn, "Maths", 5)
    x = add_session(conn, sid, date(2026, 12, 29), 50)
    update_session(conn, x, sid, date(2026, 12, 28), 20, "notes")
    s = list_sessions(conn)[0]
    assert (s.day, s.minutes, s.note) == (date(2026, 12, 28), 20, "notes")
    delete_session(conn, x)
    assert list_sessions(conn) == []


def test_sessions_newest_first(conn):
    sid = add_subject(conn, "Maths", 5)
    a = add_session(conn, sid, date(2026, 12, 29), 10)
    b = add_session(conn, sid, date(2026, 12, 28), 10)
    c = add_session(conn, sid, date(2026, 12, 29), 10)
    assert [s.id for s in list_sessions(conn)] == [c, a, b]


def test_zero_minutes_rejected(conn):
    sid = add_subject(conn, "Maths", 5)
    with pytest.raises(ValueError):
        add_session(conn, sid, date(2026, 12, 29), 0)


@pytest.mark.parametrize("seconds,minutes", [(5, 1), (1500, 25), (1800, 30)])
def test_timer_saves_on_start_day(conn, seconds, minutes):
    sid = add_subject(conn, "Maths", 5)
    start_timer(conn, sid, T0, "algebra")
    assert get_timer(conn).started_at == T0
    assert stop_timer(conn, T0 + timedelta(seconds=seconds)) == minutes
    s = list_sessions(conn)[0]
    assert (s.day, s.note) == (date(2026, 12, 29), "algebra")
    assert get_timer(conn) is None


def test_second_timer_rejected(conn):
    sid = add_subject(conn, "Maths", 5)
    start_timer(conn, sid, T0)
    with pytest.raises(ValueError):
        start_timer(conn, sid, T0)


def test_stop_without_timer_rejected(conn):
    with pytest.raises(ValueError):
        stop_timer(conn, T0)
