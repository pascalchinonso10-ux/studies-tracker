import streamlit as st

st.title("Study tracker", anchor=False)
st.write("Log your study time, set weekly goals and keep a streak going.")
st.button("Sign in with Google", type="primary", key="sign_in", on_click=st.login)
st.caption("Only you can see your study log through this app. See Privacy for what is stored.")
