from contextlib import closing

import streamlit as st

import account
import store

state = st.session_state


def add() -> None:
    with closing(account.connect()) as conn:
        try:
            store.add_subject(conn, state.new_name, state.new_goal)
        except ValueError as e:
            state.subjects_error = str(e)
            return
    state.new_name = ""


def edit(subject_id: int | None) -> None:
    state.editing_subject = subject_id


def save(i: int) -> None:
    with closing(account.connect()) as conn:
        try:
            store.update_subject(conn, i, state[f"name_{i}"], state[f"goal_{i}"])
        except ValueError as e:
            state.subjects_error = str(e)
            return
    edit(None)


def set_archived(subject_id: int, archived: bool) -> None:
    with closing(account.connect()) as conn:
        store.set_archived(conn, subject_id, archived)


def goal_input(where, value: float, key: str) -> None:
    where.number_input("Weekly goal (hours)", 0.0, 168.0, value, 0.5, format="%g", key=key)


def edit_form(s: store.Subject) -> None:
    with st.container(border=True):
        left, right = st.columns(2)
        left.text_input("Subject name", s.name, max_chars=max(store.NAME_MAX, len(s.name)), key=f"name_{s.id}")
        goal_input(right, s.goal_hours, f"goal_{s.id}")
        with st.container(horizontal=True):
            st.button("Save changes", type="primary", key=f"save_{s.id}", on_click=save, args=(s.id,))
            st.button("Cancel", key=f"cancel_{s.id}", on_click=edit, args=(None,))


with closing(account.connect()) as conn:
    subjects = store.list_subjects(conn, include_archived=True)
active = [s for s in subjects if not s.archived]
archived = [s for s in subjects if s.archived]

st.title("Subjects", anchor=False)
if "subjects_error" in state:
    st.error(state.pop("subjects_error"))

left, right = st.columns(2)
left.text_input("Subject name", max_chars=store.NAME_MAX, placeholder="e.g. Chemistry", key="new_name")
goal_input(right, 2.0, "new_goal")
st.button("Add subject", type="primary", key="add", on_click=add)

if active:
    st.subheader("Active", anchor=False)
for s in active:
    if state.get("editing_subject") == s.id:
        edit_form(s)
        continue
    cols = st.columns([4, 3, 1.3, 1.7], vertical_alignment="center")
    cols[0].text(s.name)
    cols[1].text(f"{s.goal_hours:g}h a week")
    cols[2].button("Edit", key=f"edit_{s.id}", on_click=edit, args=(s.id,))
    cols[3].button("Archive", key=f"archive_{s.id}", on_click=set_archived, args=(s.id, True))

if archived:
    st.subheader("Archived", anchor=False)
for s in archived:
    cols = st.columns([7, 3], vertical_alignment="center")
    cols[0].text(s.name)
    cols[1].button("Restore", key=f"restore_{s.id}", on_click=set_archived, args=(s.id, False))
