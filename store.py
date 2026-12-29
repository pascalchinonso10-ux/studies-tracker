"""All reading and writing of study data. Rejected input raises ValueError with a
message that is fit to show the user."""

import os
import sqlite3
import unicodedata
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

DEFAULT_PATH = Path(__file__).parent / "data" / "study.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS subjects (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE COLLATE NOCASE,
    goal_hours REAL NOT NULL CHECK (goal_hours >= 0),
    archived INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS sessions (
    id INTEGER PRIMARY KEY,
    subject_id INTEGER NOT NULL REFERENCES subjects(id),
    day TEXT NOT NULL,
    minutes INTEGER NOT NULL CHECK (minutes >= 1),
    note TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS timer (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    subject_id INTEGER NOT NULL REFERENCES subjects(id),
    started_at TEXT NOT NULL,
    note TEXT NOT NULL DEFAULT ''
);
"""


@dataclass(frozen=True)
class Subject:
    id: int
    name: str
    goal_hours: float
    archived: bool


@dataclass(frozen=True)
class Session:
    id: int
    subject_id: int
    subject: str
    day: date
    minutes: int
    note: str


@dataclass(frozen=True)
class Timer:
    subject_id: int
    started_at: datetime
    note: str


def connect(path: str | Path | None = None) -> sqlite3.Connection:
    path = Path(path or os.environ.get("STUDY_DB") or DEFAULT_PATH)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(SCHEMA)
    return conn


def _name_key(name: str) -> str:
    return unicodedata.normalize("NFKC", name).casefold()


def _clean_name(conn, name: str, subject_id: int | None = None) -> str:
    """Tidy a name and check no other subject has it. SQLite's own NOCASE only knows A-Z."""
    name = " ".join(name.split())
    if not name:
        raise ValueError("Enter a subject name.")
    for other in list_subjects(conn, include_archived=True):
        if other.id != subject_id and _name_key(other.name) == _name_key(name):
            raise _duplicate(name)
    return name


def _duplicate(name: str) -> ValueError:
    return ValueError(f'You already have a subject called "{name}". Check Archived too.')


def add_subject(conn, name: str, goal_hours: float) -> int:
    name = _clean_name(conn, name)
    try:
        with conn:
            return conn.execute(
                "INSERT INTO subjects (name, goal_hours) VALUES (?, ?)", (name, goal_hours)
            ).lastrowid
    except sqlite3.IntegrityError as e:
        raise _subject_error(e, name) from e


def update_subject(conn, subject_id: int, name: str, goal_hours: float) -> None:
    name = _clean_name(conn, name, subject_id)
    try:
        with conn:
            conn.execute(
                "UPDATE subjects SET name = ?, goal_hours = ? WHERE id = ?",
                (name, goal_hours, subject_id),
            )
    except sqlite3.IntegrityError as e:
        raise _subject_error(e, name) from e


def _subject_error(error: sqlite3.IntegrityError, name: str) -> ValueError:
    if "UNIQUE" in str(error):
        return _duplicate(name)
    return ValueError("The weekly goal can't be negative.")


def set_archived(conn, subject_id: int, archived: bool) -> None:
    with conn:
        conn.execute("UPDATE subjects SET archived = ? WHERE id = ?", (int(archived), subject_id))


def list_subjects(conn, include_archived: bool = False) -> list[Subject]:
    rows = conn.execute(
        "SELECT id, name, goal_hours, archived FROM subjects"
        " WHERE archived = 0 OR ? ORDER BY name COLLATE NOCASE",
        (int(include_archived),),
    )
    return [Subject(i, name, goal, bool(archived)) for i, name, goal, archived in rows]


def _check_minutes(minutes: int) -> None:
    if minutes < 1:
        raise ValueError("A session must be at least 1 minute.")


def _insert_session(conn, subject_id: int, day: date, minutes: int, note: str) -> int:
    return conn.execute(
        "INSERT INTO sessions (subject_id, day, minutes, note) VALUES (?, ?, ?, ?)",
        (subject_id, day.isoformat(), minutes, note.strip()),
    ).lastrowid


def add_session(conn, subject_id: int, day: date, minutes: int, note: str = "") -> int:
    _check_minutes(minutes)
    with conn:
        return _insert_session(conn, subject_id, day, minutes, note)


def update_session(conn, session_id: int, subject_id: int, day: date, minutes: int, note: str) -> None:
    _check_minutes(minutes)
    with conn:
        conn.execute(
            "UPDATE sessions SET subject_id = ?, day = ?, minutes = ?, note = ? WHERE id = ?",
            (subject_id, day.isoformat(), minutes, note.strip(), session_id),
        )


def delete_session(conn, session_id: int) -> None:
    with conn:
        conn.execute("DELETE FROM sessions WHERE id = ?", (session_id,))


def list_sessions(conn) -> list[Session]:
    rows = conn.execute(
        "SELECT s.id, s.subject_id, u.name, s.day, s.minutes, s.note"
        " FROM sessions s JOIN subjects u ON u.id = s.subject_id"
        " ORDER BY s.day DESC, s.id DESC"
    )
    return [Session(i, sid, name, date.fromisoformat(day), m, note) for i, sid, name, day, m, note in rows]


def start_timer(conn, subject_id: int, now: datetime, note: str = "") -> None:
    if get_timer(conn):
        raise ValueError("A timer is already running.")
    with conn:
        conn.execute(
            "INSERT INTO timer (id, subject_id, started_at, note) VALUES (1, ?, ?, ?)",
            (subject_id, now.isoformat(), note.strip()),
        )


def get_timer(conn) -> Timer | None:
    row = conn.execute("SELECT subject_id, started_at, note FROM timer").fetchone()
    return Timer(row[0], datetime.fromisoformat(row[1]), row[2]) if row else None


def stop_timer(conn, now: datetime) -> int:
    timer = get_timer(conn)
    if timer is None:
        raise ValueError("No timer is running.")
    minutes = max(1, round((now - timer.started_at).total_seconds() / 60))
    with conn:
        _insert_session(conn, timer.subject_id, timer.started_at.date(), minutes, timer.note)
        conn.execute("DELETE FROM timer")
    return minutes
