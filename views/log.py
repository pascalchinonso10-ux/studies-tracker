from contextlib import closing
from datetime import date, datetime, timedelta

import streamlit as st

import account
import localtime
import store
from stats import format_minutes

TIMER, MANUAL = "Use timer", "Type minutes"
DAY_MINUTES = 24 * 60
LONG_TIMER_MINUTES = 12 * 60
state = st.session_state


# Button handlers run before the page redraws, so they open their own connection.

def start() -> None:
    with closing(account.connect()) as conn:
        try:
            store.start_timer(conn, state.subject, localtime.now(), state.note)
        except ValueError as e:
            state.log_error = str(e)


def stop() -> None:
    with closing(account.connect()) as conn:
        try:
            minutes = store.stop_timer(conn, localtime.now())
        except ValueError as e:
            state.log_error = str(e)
            return
    state.log_saved = f"Saved {format_minutes(minutes)}."
    if minutes > LONG_TIMER_MINUTES:
        state.log_warning = (
            "That session was over 12 hours. Edit it below if you forgot to stop the timer."
        )


def refresh_day() -> None:
    """Default the date to today, and move it on if the page was left open past midnight.
    A date the user picked themselves is left alone."""
    today = localtime.today()
    if "day" not in state or (state.day == state.get("form_date") and state.day != today):
        state.day = today
    state.form_date = today


def save() -> None:
    refresh_day()
    with closing(account.connect()) as conn:
        try:
            store.add_session(conn, state.subject, state.day, state.minutes, state.note)
        except ValueError as e:
            state.log_error = str(e)
            return
    state.log_saved = f"Saved {format_minutes(state.minutes)}."
    state.note = ""


def edit(session_id: int | None) -> None:
    state.editing_session = session_id


def save_edit(i: int) -> None:
    with closing(account.connect()) as conn:
        try:
            store.update_session(
                conn, i, state[f"edit_subject_{i}"], state[f"edit_day_{i}"],
                state[f"edit_minutes_{i}"], state[f"edit_note_{i}"],
            )
        except ValueError as e:
            state.log_error = str(e)
    edit(None)


def delete(session_id: int) -> None:
    with closing(account.connect()) as conn:
        store.delete_session(conn, session_id)


@st.fragment(run_every="1s")
def clock(started_at: datetime) -> None:
    seconds = max(0, int((localtime.now() - started_at).total_seconds()))
    st.header(f"{seconds // 3600:02}:{seconds // 60 % 60:02}:{seconds % 60:02}", anchor=False)


def day_label(day: date) -> str:
    if day == localtime.today():
        return "Today"
    if day == localtime.today() - timedelta(days=1):
        return "Yesterday"
    return f"{day.day} {day:%b %Y}"


def entry_form(subjects: list[store.Subject]) -> None:
    names = {s.id: s.name for s in subjects}
    st.selectbox("Subject", names, format_func=names.get, key="subject")
    mode = st.radio("How to log time", [TIMER, MANUAL], horizontal=True, key="mode")
    st.text_input("Note (optional)", max_chars=store.NOTE_MAX,
                  placeholder="What did you work on?", key="note")
    if mode == TIMER:
        st.button("Start", type="primary", key="start", on_click=start)
        return
    refresh_day()
    left, right = st.columns(2)
    left.date_input("Date", max_value=localtime.today(), key="day")
    right.number_input("Minutes", 1, DAY_MINUTES, 30, key="minutes")
    st.button("Save session", type="primary", key="save", on_click=save)


def running_timer(timer: store.Timer, names: dict[int, str]) -> None:
    st.text(f"Studying {names[timer.subject_id]}")
    if timer.note:
        st.text(timer.note)
    clock(timer.started_at)
    st.button("Stop and save", type="primary", key="stop", on_click=stop)


def edit_form(s: store.Session, subjects: list[store.Subject]) -> None:
    # The session's own subject stays available even if it has been archived.
    names = {x.id: x.name for x in subjects if not x.archived or x.id == s.subject_id}
    with st.container(border=True):
        st.selectbox("Subject", names, index=list(names).index(s.subject_id),
                     format_func=names.get, key=f"edit_subject_{s.id}")
        left, right = st.columns(2)
        left.date_input("Date", s.day, max_value=max(localtime.today(), s.day), key=f"edit_day_{s.id}")
        right.number_input("Minutes", 1, max(DAY_MINUTES, s.minutes), s.minutes,
                           key=f"edit_minutes_{s.id}")
        st.text_input("Note", s.note, max_chars=max(store.NOTE_MAX, len(s.note)),
                      key=f"edit_note_{s.id}")
        with st.container(horizontal=True):
            st.button("Save changes", type="primary", key=f"edit_save_{s.id}",
                      on_click=save_edit, args=(s.id,))
            st.button("Cancel", key=f"edit_cancel_{s.id}", on_click=edit, args=(None,))


def session_row(s: store.Session) -> None:
    cols = st.columns([2, 2, 1.5, 3, 1.3, 1.5], vertical_alignment="center")
    for col, text in zip(cols, (day_label(s.day), s.subject, format_minutes(s.minutes), s.note)):
        col.text(text)
    cols[4].button("Edit", key=f"edit_{s.id}", on_click=edit, args=(s.id,))
    cols[5].button("Delete", key=f"delete_{s.id}", on_click=delete, args=(s.id,))


with closing(account.connect()) as conn:
    subjects = store.list_subjects(conn, include_archived=True)
    sessions = store.list_sessions(conn)[:20]
    timer = store.get_timer(conn)
active = [s for s in subjects if not s.archived]

st.title("Log a session", anchor=False)
for key, show in (("log_saved", st.success), ("log_warning", st.warning), ("log_error", st.error)):
    if key in state:
        show(state.pop(key))

if timer:
    running_timer(timer, {s.id: s.name for s in subjects})
elif active:
    entry_form(active)
else:
    st.info("Add a subject on the Subjects page to start logging.")

if sessions:
    st.subheader("Recent sessions", anchor=False)
    for session in sessions:
        if state.get("editing_session") == session.id:
            edit_form(session, subjects)
        else:
            session_row(session)
