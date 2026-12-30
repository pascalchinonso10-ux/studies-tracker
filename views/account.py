import streamlit as st

import account
import store

state = st.session_state


def delete_all() -> None:
    store.delete_everything(account.connect())
    state.confirm_delete = False
    state.data_deleted = True


st.title("Account", anchor=False)
if state.pop("data_deleted", False):
    st.success("Everything you had stored has been deleted.")

if st.user.get("email"):
    st.text(f"Signed in as {st.user['email']}")
st.button("Sign out", key="sign_out", on_click=st.logout)

st.subheader("Delete my data", anchor=False)
st.write("This removes all your subjects, sessions and notes. It can't be undone.")
confirmed = st.checkbox("I want to delete everything I've stored", key="confirm_delete")
st.button("Delete my data", key="delete_all", disabled=not confirmed, on_click=delete_all)
