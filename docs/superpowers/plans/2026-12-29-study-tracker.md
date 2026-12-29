# Study Tracker Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A local browser app for logging study sessions and seeing progress against weekly goals.

**Architecture:** `store.py` owns all SQLite access, `stats.py` holds pure calculations, and one file per page in `views/` draws the screen. Pages never contain SQL or date arithmetic.

**Tech Stack:** Python 3.14, Streamlit, SQLite (`sqlite3`), pytest, Git.

**Spec:** `docs/superpowers/specs/2026-12-29-study-tracker-design.md` (layout: `wireframe.html`)

## Global Constraints

- Windows 11, Python 3.14, using the existing `.venv`. Commands below run from the project root in PowerShell.
- Data stays in one local file: `data/study.db`, never committed. The `STUDY_DB` environment variable overrides the path for tests.
- Weeks start on Monday. Sessions are whole minutes, minimum 1.
- A timed session belongs to the day it started.
- No login, multiple users, reminders or phone app.

## Review Focus

1. Page refreshed while the timer runs: the timer continues (Task 3).
2. Same subject added twice, or with different capitals or spaces: friendly message, no crash (Tasks 1, 4).
3. First run with no subjects: Log points to Subjects, and Dashboard shows zeros (Tasks 3, 5).
4. Weekly goal of 0: no division error (Tasks 2, 5).
5. Editing an old session whose subject is archived: its subject is kept (Task 3).

## Files

| File | Responsibility |
|---|---|
| `store.py` | Schema, subjects, sessions, running timer |
| `stats.py` | Totals, streak, formatting |
| `views/log.py`, `views/subjects.py`, `views/dashboard.py` | One page each |
| `main.py` | Entry point and navigation; replaces the PyCharm sample |
| `tests/` | `test_store.py`, `test_stats.py`, `test_log.py`, `test_subjects.py`, `test_dashboard.py`, `conftest.py` |

---

### Task 1: Project setup and storage

**Files:** Create `.gitignore`, `requirements.txt`, `pytest.ini`, `store.py`, `tests/conftest.py`, `tests/test_store.py`

**Produces** (`store.py`):

```python
@dataclass(frozen=True)
class Subject: id: int; name: str; goal_hours: float; archived: bool
@dataclass(frozen=True)
class Session: id: int; subject_id: int; subject: str; day: date; minutes: int; note: str
@dataclass(frozen=True)
class Timer: subject_id: int; started_at: datetime; note: str   # timezone-aware

def connect(path: str | Path | None = None) -> sqlite3.Connection  # None: STUDY_DB, else data/study.db
def add_subject(conn, name: str, goal_hours: float) -> int
def update_subject(conn, subject_id: int, name: str, goal_hours: float) -> None
def set_archived(conn, subject_id: int, archived: bool) -> None
def list_subjects(conn, include_archived: bool = False) -> list[Subject]   # by name
def add_session(conn, subject_id: int, day: date, minutes: int, note: str = "") -> int
def update_session(conn, session_id: int, subject_id: int, day: date, minutes: int, note: str) -> None
def delete_session(conn, session_id: int) -> None
def list_sessions(conn) -> list[Session]   # newest day first, then newest id
def start_timer(conn, subject_id: int, now: datetime, note: str = "") -> None
def get_timer(conn) -> Timer | None
def stop_timer(conn, now: datetime) -> int   # saves the session, clears the timer, returns minutes
```

- [ ] **Step 1: Set up.** Run `git init`. `.gitignore`: `.venv/`, `.idea/`, `data/`, `__pycache__/`, `.pytest_cache/`. `requirements.txt`: `streamlit`, `pytest`. `pytest.ini`: `[pytest]`, `pythonpath = .`, `testpaths = tests`.
- [ ] **Step 2: Install.** Run `.venv\Scripts\python -m pip install -r requirements.txt`, then pin both lines to the installed versions with `==`. Expected: `.venv\Scripts\python -c "import streamlit, pytest"` exits cleanly.
- [ ] **Step 3: Write failing tests.** `conftest.py` has a `conn` fixture: sets `STUDY_DB` to `tmp_path / "test.db"`, yields `connect()`, then closes it.

```python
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
```

- [ ] **Step 4:** Run `.venv\Scripts\python -m pytest tests/test_store.py -v`. Expected: FAIL, no module `store`.
- [ ] **Step 5: Implement `store.py`.** Tables `subjects`, `sessions`, and `timer` (single row, `CHECK (id = 1)`). `connect` creates the parent folder and tables and turns foreign keys on. Names are stripped and unique with `COLLATE NOCASE`. Every rejection is a `ValueError` with a message fit to show the user. Timer minutes are `max(1, round(seconds / 60))`; stopping saves and clears in one transaction. `stop_timer` with no timer raises `ValueError`.
- [ ] **Step 6:** Run the Step 4 command. Expected: PASS.
- [ ] **Step 7:** Commit these files plus `docs/` and `wireframe.html`: `feat: add study data storage`.

### Task 2: Calculations

**Files:** Create `stats.py`, `tests/test_stats.py`

**Consumes:** `Session`, `Subject` from Task 1.

**Produces:**

```python
def minutes_on(sessions: list[Session], day: date) -> int
def week_sessions(sessions: list[Session], today: date) -> list[Session]  # Monday to Sunday containing today
def minutes_by_subject(sessions: list[Session]) -> dict[str, int]          # largest first
def streak(sessions: list[Session], today: date) -> int
def goal_minutes(subjects: list[Subject]) -> int                            # active subjects only
def progress(done: int, goal: int) -> float                                 # 0.0 to 1.0; 0.0 when goal is 0
def format_minutes(minutes: int) -> str
```

- [ ] **Step 1: Write failing tests.** Helper `s(day, minutes=30, subject="Maths")` builds a `Session`; `D = date(2026, 12, 29)` is a Tuesday.

```python
def ago(n): return D - timedelta(days=n)

@pytest.mark.parametrize("days,expected", [
    ([], 0), ([0], 1), ([0, 0], 1), ([0, 1, 2], 3),
    ([1, 2], 2),      # nothing yet today: still stands
    ([2, 3], 0),      # missed all of yesterday: reset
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
```

- [ ] **Step 2:** Run `.venv\Scripts\python -m pytest tests/test_stats.py -v`. Expected: FAIL, no module `stats`.
- [ ] **Step 3:** Implement `stats.py` to the signatures above.
- [ ] **Step 4:** Run the Step 2 command. Expected: PASS.
- [ ] **Step 5:** Commit: `feat: add totals and streak calculations`.

### Task 3: Log page

**Files:** Create `views/log.py`, `tests/test_log.py`; replace `main.py`

**Consumes:** Task 1 functions; `format_minutes` from Task 2.

**Produces:** `main.py` registers pages with `st.navigation`. Later tasks add theirs in the order Log, Dashboard, Subjects. Each view opens its own connection and closes it at the end of the run.

Widget keys: `subject`, `mode` (radio: `Use timer` / `Type minutes`), `note`, `start`, `stop`, `day`, `minutes`, `save`, and per session `edit_<id>`, `delete_<id>`, `edit_subject_<id>`, `edit_day_<id>`, `edit_minutes_<id>`, `edit_note_<id>`, `edit_save_<id>`.

- [ ] **Step 1: Write failing tests** with `AppTest.from_file("views/log.py", default_timeout=30)` and the `conn` fixture. Every test also asserts `not at.exception`.

| Test | Asserts |
|---|---|
| `test_no_subjects` | `at.info[0].value == "Add a subject on the Subjects page to start logging."` |
| `test_manual_save` | Choose `Type minutes`, set 45, click `save`: one stored session of 45 minutes dated today |
| `test_timer_survives_refresh` | Click `start`, run a brand-new `AppTest`: `stop` exists and `start` doesn't; clicking `stop` stores one session |
| `test_edit_keeps_archived_subject` | Archive the session's subject, click `edit_<id>`, change minutes, save: `subject_id` unchanged, minutes updated |
| `test_delete` | Click `delete_<id>`: session gone |

- [ ] **Step 2:** Run `.venv\Scripts\python -m pytest tests/test_log.py -v`. Expected: FAIL, `views/log.py` missing.
- [ ] **Step 3: Implement** the page to match the wireframe's Log screen.
  - The running clock is an `st.fragment(run_every="1s")` showing `HH:MM:SS`. `now` is always `datetime.now().astimezone()`.
  - While a timer runs, show its subject and note as text and hide the entry form. The stop button reads `Stop and save`.
  - Date inputs cannot go past today. Minutes run from 1 to 1440.
  - If a stopped timer exceeds 12 hours, still save it and warn: `That session was over 12 hours. Edit it below if you forgot to stop the timer.`
  - Recent sessions shows the latest 20, with Edit opening an inline form.
- [ ] **Step 4:** Run the Step 2 command. Expected: PASS.
- [ ] **Step 5:** Commit: `feat: add log page`.

### Task 4: Subjects page

**Files:** Create `views/subjects.py`, `tests/test_subjects.py`; modify `main.py`

**Consumes:** Task 1 subject functions.

Widget keys: `new_name`, `new_goal`, `add`, and per subject `edit_<id>`, `name_<id>`, `goal_<id>`, `save_<id>`, `archive_<id>`, `restore_<id>`.

- [ ] **Step 1: Write failing tests** using `AppTest` as in Task 3.

| Test | Asserts |
|---|---|
| `test_add` | Name `Maths`, goal 5, click `add`: stored with `goal_hours == 5` |
| `test_duplicate_shows_error` | Add `maths` when `Maths` exists: one `at.error`, no exception, still one subject |
| `test_edit` | Change the goal to 3 and save: stored as 3 |
| `test_archive_and_restore` | `archive_<id>` sets archived; `restore_<id>` clears it |

- [ ] **Step 2:** Run `.venv\Scripts\python -m pytest tests/test_subjects.py -v`. Expected: FAIL, view missing.
- [ ] **Step 3: Implement** to match the wireframe's Subjects screen. Goals run from 0 to 168 hours in steps of 0.5, default 2. Show each `ValueError` message with `st.error`. Hide the Archived heading when there are none.
- [ ] **Step 4:** Run the Step 2 command. Expected: PASS.
- [ ] **Step 5:** Commit: `feat: add subjects page`.

### Task 5: Dashboard and final check

**Files:** Create `views/dashboard.py`, `tests/test_dashboard.py`, `README.md`; modify `main.py`

**Consumes:** `list_subjects`, `list_sessions`, and every function in `stats.py`.

- [ ] **Step 1: Write failing tests** using `AppTest`. Metrics appear in the order Today, This week, Streak.

| Test | Asserts |
|---|---|
| `test_empty` | Metric values `["0m", "0m / 0m", "0 days"]`; an info message; no exception |
| `test_with_session` | Goal 10h, 80 minutes today: `["1h 20m", "1h 20m / 10h", "1 day"]` |
| `test_zero_goal` | Goal 0, 30 minutes today: no exception, second metric `"30m / 0m"` |

- [ ] **Step 2:** Run `.venv\Scripts\python -m pytest tests/test_dashboard.py -v`. Expected: FAIL, view missing.
- [ ] **Step 3: Implement** to match the wireframe's Dashboard: three metrics, a weekly goal progress bar, then a horizontal bar chart of this week's hours per subject, largest first. With no sessions this week, replace the chart with `st.info("No study logged this week yet.")`.
- [ ] **Step 4:** Write `README.md`: how to install, start (`.venv\Scripts\python -m streamlit run main.py`), run tests, and back up (`data/study.db`).
- [ ] **Step 5:** Run `.venv\Scripts\python -m pytest -v`. Expected: all PASS.
- [ ] **Step 6:** Start the app and compare each page with `wireframe.html`. Add a subject, log by minutes and by timer, refresh mid-timer, then edit and delete. Use a temporary `STUDY_DB` so test entries don't reach the real data.
- [ ] **Step 7:** Commit: `feat: add dashboard and readme`.
