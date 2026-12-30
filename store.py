"""All reading and writing of study data. Everything is limited to one person: the
user a Db was opened for. Rejected input raises ValueError with a message that is
fit to show them.

Runs on a local SQLite file, or on Postgres when given a database URL."""

import os
import sqlite3
import unicodedata
from contextlib import closing
from dataclasses import dataclass
from datetime import date, datetime
from functools import lru_cache
from pathlib import Path

import sqlalchemy as sa
from sqlalchemy.exc import IntegrityError

DEFAULT_PATH = Path(__file__).parent / "data" / "study.db"
LOCAL_USER = "local"
PG_SCHEMA = "study"  # not "public", which Supabase can expose through its web API

MAX_SUBJECTS = 100
MAX_SESSIONS = 20_000
NAME_MAX = 80
NOTE_MAX = 500

_meta = sa.MetaData(schema=PG_SCHEMA)

_subjects = sa.Table(
    "subjects", _meta,
    sa.Column("id", sa.Integer, primary_key=True),
    sa.Column("user_id", sa.Text, nullable=False),
    sa.Column("name", sa.Text, nullable=False),
    sa.Column("name_key", sa.Text, nullable=False),
    sa.Column("goal_hours", sa.Float, sa.CheckConstraint("goal_hours >= 0"), nullable=False),
    sa.Column("archived", sa.Boolean, nullable=False, default=False),
    sa.UniqueConstraint("user_id", "name_key"),
    sa.UniqueConstraint("user_id", "id"),
)


def _own_subject():
    """Makes the database itself refuse a link to another person's subject."""
    return sa.ForeignKeyConstraint(["user_id", "subject_id"], [_subjects.c.user_id, _subjects.c.id])


_sessions = sa.Table(
    "sessions", _meta,
    sa.Column("id", sa.Integer, primary_key=True),
    sa.Column("user_id", sa.Text, nullable=False),
    sa.Column("subject_id", sa.Integer, nullable=False),
    sa.Column("day", sa.Date, nullable=False),
    sa.Column("minutes", sa.Integer, sa.CheckConstraint("minutes >= 1"), nullable=False),
    sa.Column("note", sa.Text, nullable=False, default=""),
    _own_subject(),
    sa.Index("sessions_by_user_day", "user_id", "day"),
)

_timers = sa.Table(
    "timers", _meta,
    sa.Column("user_id", sa.Text, primary_key=True),
    sa.Column("subject_id", sa.Integer, nullable=False),
    sa.Column("started_at", sa.Text, nullable=False),  # ISO text keeps the time zone it began in
    sa.Column("note", sa.Text, nullable=False, default=""),
    _own_subject(),
)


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


@dataclass(frozen=True)
class Db:
    engine: sa.Engine
    user: str

    def close(self) -> None:
        """Connections are borrowed per operation, so there is nothing to hold open."""


# --- Opening -------------------------------------------------------------------------


def connect(user: str = LOCAL_USER, url: str | None = None) -> Db:
    if not user:
        raise ValueError("A user is required.")
    if url:
        return Db(_postgres(url), user)
    return Db(_sqlite(str(os.environ.get("STUDY_DB") or DEFAULT_PATH)), user)


@lru_cache
def _postgres(url: str, schema: str = PG_SCHEMA) -> sa.Engine:
    engine = sa.create_engine(
        sa.make_url(url).set(drivername="postgresql+psycopg"),
        pool_size=3, max_overflow=5, pool_pre_ping=True, hide_parameters=True,
        connect_args={"connect_timeout": 10},
        execution_options={"schema_translate_map": {PG_SCHEMA: schema}},
    )
    with engine.begin() as c:
        c.execute(sa.schema.CreateSchema(schema, if_not_exists=True))
        _meta.create_all(c)
    return engine


@lru_cache
def _sqlite(path: str) -> sa.Engine:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    _upgrade_single_user_file(Path(path))
    engine = sa.create_engine(
        sa.URL.create("sqlite", database=path), poolclass=sa.NullPool,
        execution_options={"schema_translate_map": {PG_SCHEMA: None}},
    )

    @sa.event.listens_for(engine, "connect")
    def _enforce_links(connection, _record):
        connection.execute("PRAGMA foreign_keys = ON")

    _meta.create_all(engine)
    return engine


def forget_engines() -> None:
    _postgres.cache_clear()
    _sqlite.cache_clear()


def _sqlite_table_statements() -> list[str]:
    blank = sa.create_engine(
        "sqlite://", execution_options={"schema_translate_map": {PG_SCHEMA: None}})
    _meta.create_all(blank)
    with blank.connect() as c:
        return list(c.scalars(sa.text(
            "SELECT sql FROM sqlite_master WHERE sql IS NOT NULL ORDER BY rowid")))


def _upgrade_single_user_file(path: Path) -> None:
    """Bring a file from before accounts existed up to date, keeping a copy beside it."""
    if not path.exists():
        return
    with closing(sqlite3.connect(path, isolation_level=None)) as c:
        columns = [row[1] for row in c.execute("PRAGMA table_info(subjects)")]
        if not columns or "user_id" in columns:
            return
        with closing(sqlite3.connect(path.with_name(f"{path.stem}.before-accounts.db"))) as copy:
            c.backup(copy)
        c.create_function("name_key", 1, _name_key)
        statements = _sqlite_table_statements()
        c.execute("BEGIN IMMEDIATE")
        try:
            for table in ("subjects", "sessions", "timer"):
                c.execute(f"ALTER TABLE {table} RENAME TO old_{table}")
            for statement in statements:
                c.execute(statement)
            c.execute("INSERT INTO subjects (id, user_id, name, name_key, goal_hours, archived)"
                      " SELECT id, ?, name, name_key(name), goal_hours, archived FROM old_subjects",
                      (LOCAL_USER,))
            c.execute("INSERT INTO sessions (id, user_id, subject_id, day, minutes, note)"
                      " SELECT id, ?, subject_id, day, minutes, note FROM old_sessions", (LOCAL_USER,))
            c.execute("INSERT INTO timers (user_id, subject_id, started_at, note)"
                      " SELECT ?, subject_id, started_at, note FROM old_timer", (LOCAL_USER,))
            for table in ("timer", "sessions", "subjects"):
                c.execute(f"DROP TABLE old_{table}")
            c.execute("COMMIT")
        except BaseException:
            c.execute("ROLLBACK")
            raise


# --- Subjects ------------------------------------------------------------------------


def _name_key(name: str) -> str:
    return unicodedata.normalize("NFKC", name).casefold()


def _clean_name(name: str) -> str:
    name = " ".join(name.split())
    if not name:
        raise ValueError("Enter a subject name.")
    if len(name) > NAME_MAX:
        raise ValueError(f"Keep subject names to {NAME_MAX} characters.")
    return name


def _subject_error(db: Db, name: str, subject_id: int | None = None) -> ValueError:
    for other in list_subjects(db, include_archived=True):
        if other.id != subject_id and _name_key(other.name) == _name_key(name):
            return ValueError(f'You already have a subject called "{name}". Check Archived too.')
    return ValueError("The weekly goal can't be negative.")


def add_subject(db: Db, name: str, goal_hours: float) -> int:
    name = _clean_name(name)
    try:
        with db.engine.begin() as c:
            if _count(c, _subjects, db.user) >= MAX_SUBJECTS:
                raise ValueError(f"You can have up to {MAX_SUBJECTS} subjects.")
            return c.execute(_subjects.insert().values(
                user_id=db.user, name=name, name_key=_name_key(name), goal_hours=goal_hours,
            )).inserted_primary_key[0]
    except IntegrityError as e:
        raise _subject_error(db, name) from e


def update_subject(db: Db, subject_id: int, name: str, goal_hours: float) -> None:
    name = _clean_name(name)
    try:
        with db.engine.begin() as c:
            c.execute(_mine(_subjects.update(), _subjects, db, subject_id).values(
                name=name, name_key=_name_key(name), goal_hours=goal_hours))
    except IntegrityError as e:
        raise _subject_error(db, name, subject_id) from e


def set_archived(db: Db, subject_id: int, archived: bool) -> None:
    with db.engine.begin() as c:
        c.execute(_mine(_subjects.update(), _subjects, db, subject_id).values(archived=archived))


def list_subjects(db: Db, include_archived: bool = False) -> list[Subject]:
    t = _subjects.c
    query = sa.select(t.id, t.name, t.goal_hours, t.archived).where(t.user_id == db.user)
    if not include_archived:
        query = query.where(t.archived.is_(False))
    with db.engine.connect() as c:
        return [Subject(*row) for row in c.execute(query.order_by(t.name_key))]


# --- Sessions ------------------------------------------------------------------------


def _mine(statement, table: sa.Table, db: Db, row_id: int):
    return statement.where(table.c.user_id == db.user, table.c.id == row_id)


def _count(c, table: sa.Table, user: str) -> int:
    return c.scalar(sa.select(sa.func.count()).select_from(table).where(table.c.user_id == user))


def _check_minutes(minutes: int) -> None:
    if minutes < 1:
        raise ValueError("A session must be at least 1 minute.")


def _clean_note(note: str) -> str:
    note = note.strip()
    if len(note) > NOTE_MAX:
        raise ValueError(f"Keep notes to {NOTE_MAX} characters.")
    return note


def _no_subject() -> ValueError:
    return ValueError("That subject no longer exists.")


def _insert_session(c, db: Db, subject_id: int, day: date, minutes: int, note: str) -> int:
    if _count(c, _sessions, db.user) >= MAX_SESSIONS:
        raise ValueError(f"You can store up to {MAX_SESSIONS:,} sessions.")
    return c.execute(_sessions.insert().values(
        user_id=db.user, subject_id=subject_id, day=day, minutes=minutes, note=note,
    )).inserted_primary_key[0]


def add_session(db: Db, subject_id: int, day: date, minutes: int, note: str = "") -> int:
    _check_minutes(minutes)
    note = _clean_note(note)
    try:
        with db.engine.begin() as c:
            return _insert_session(c, db, subject_id, day, minutes, note)
    except IntegrityError as e:
        raise _no_subject() from e


def update_session(db: Db, session_id: int, subject_id: int, day: date, minutes: int, note: str) -> None:
    _check_minutes(minutes)
    note = _clean_note(note)
    try:
        with db.engine.begin() as c:
            changed = c.execute(_mine(_sessions.update(), _sessions, db, session_id).values(
                subject_id=subject_id, day=day, minutes=minutes, note=note)).rowcount
    except IntegrityError as e:
        raise _no_subject() from e
    if not changed:
        raise ValueError("That session no longer exists.")


def delete_session(db: Db, session_id: int) -> None:
    with db.engine.begin() as c:
        c.execute(_mine(_sessions.delete(), _sessions, db, session_id))


def list_sessions(db: Db) -> list[Session]:
    s, u = _sessions.c, _subjects.c
    query = (
        sa.select(s.id, s.subject_id, u.name, s.day, s.minutes, s.note)
        .join_from(_sessions, _subjects, sa.and_(u.id == s.subject_id, u.user_id == s.user_id))
        .where(s.user_id == db.user)
        .order_by(s.day.desc(), s.id.desc())
    )
    with db.engine.connect() as c:
        return [Session(*row) for row in c.execute(query)]


# --- Timer ---------------------------------------------------------------------------


def start_timer(db: Db, subject_id: int, now: datetime, note: str = "") -> None:
    note = _clean_note(note)
    try:
        with db.engine.begin() as c:
            c.execute(_timers.insert().values(
                user_id=db.user, subject_id=subject_id, started_at=now.isoformat(), note=note))
    except IntegrityError as e:
        raise (ValueError("A timer is already running.") if get_timer(db) else _no_subject()) from e


def get_timer(db: Db) -> Timer | None:
    t = _timers.c
    with db.engine.connect() as c:
        row = c.execute(sa.select(t.subject_id, t.started_at, t.note).where(t.user_id == db.user)).first()
    return Timer(row.subject_id, datetime.fromisoformat(row.started_at), row.note) if row else None


def stop_timer(db: Db, now: datetime) -> int:
    timer = get_timer(db)
    if timer is None:
        raise ValueError("No timer is running.")
    minutes = max(1, round((now - timer.started_at).total_seconds() / 60))
    with db.engine.begin() as c:
        # Deleting first means two tabs pressing Stop can't both save the session.
        if not c.execute(_timers.delete().where(_timers.c.user_id == db.user)).rowcount:
            raise ValueError("No timer is running.")
        _insert_session(c, db, timer.subject_id, timer.started_at.date(), minutes, timer.note)
    return minutes


# --- Leaving -------------------------------------------------------------------------


def delete_everything(db: Db) -> None:
    with db.engine.begin() as c:
        for table in (_timers, _sessions, _subjects):
            c.execute(table.delete().where(table.c.user_id == db.user))
