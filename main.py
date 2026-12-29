"""Study tracker. Start with: python -m streamlit run main.py"""

import streamlit as st

st.set_page_config(page_title="Study tracker")

st.navigation([
    st.Page("views/log.py", title="Log", default=True),
    st.Page("views/dashboard.py", title="Dashboard"),
    st.Page("views/subjects.py", title="Subjects"),
]).run()
