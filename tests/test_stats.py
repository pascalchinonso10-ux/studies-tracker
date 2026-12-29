from datetime import date, timedelta

import pytest

from stats import (
    format_minutes, goal_minutes, minutes_by_subject, minutes_on, progress, streak, week_sessions,
)
from store import Session, Subject

D = date(2026, 12, 29)  # a Tuesday


def s(day, minutes=30, subject="Maths"):
    return Session(1, 1, subject, day, minutes, "")


def ago(n):
    return D - timedelta(days=n)


@pytest.mark.parametrize("days,expected", [
    ([], 0), ([0], 1), ([0, 0], 1), ([0, 1, 2], 3),
    ([1, 2], 2),  # nothing yet today: still stands
    ([2, 3], 0),  # missed all of yesterday: reset
    ([0, 2], 1),
])
def test_streak(days, expected):
    assert streak([s(ago(n)) for n in days], D) == expected


def test_week_starts_monday():
    monday, sunday_before = s(ago(1)), s(ago(2))
    assert week_sessions([monday, sunday_before], D) == [monday]


def test_totals():
    rows = [s(D, 30, "Biology"), s(D, 50), s(ago(1), 10)]
    assert minutes_on(rows, D) == 80
    assert list(minutes_by_subject(rows).items()) == [("Maths", 60), ("Biology", 30)]


def test_goal_skips_archived():
    assert goal_minutes([Subject(1, "A", 1.5, False), Subject(2, "B", 4, True)]) == 90


@pytest.mark.parametrize("done,goal,expected", [(0, 0, 0.0), (60, 0, 0.0), (30, 60, 0.5), (90, 60, 1.0)])
def test_progress(done, goal, expected):
    assert progress(done, goal) == expected


@pytest.mark.parametrize("m,text", [(0, "0m"), (45, "45m"), (60, "1h"), (80, "1h 20m")])
def test_format(m, text):
    assert format_minutes(m) == text
