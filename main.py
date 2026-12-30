"""Study tracker. Start with: python -m streamlit run main.py"""

import streamlit as st

import account

st.set_page_config(page_title="Study tracker")

mode = account.mode()
if mode == "closed":
    st.error("This app isn't set up yet. If it's yours, see \"Put it online\" in the README.")
    st.stop()

privacy = st.Page("views/privacy.py", title="Privacy")
if mode == "online" and not account.signed_in_id():
    pages = [st.Page("views/sign_in.py", title="Sign in", default=True), privacy]
else:
    pages = [
        st.Page("views/log.py", title="Log", default=True),
        st.Page("views/dashboard.py", title="Dashboard"),
        st.Page("views/subjects.py", title="Subjects"),
    ]
    if mode == "online":
        pages += [st.Page("views/account.py", title="Account"), privacy]
st.navigation(pages).run()
