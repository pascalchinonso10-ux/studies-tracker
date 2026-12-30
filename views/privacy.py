import streamlit as st

st.title("Privacy", anchor=False)
st.markdown("""
**What is stored:** an ID number that Google gives your account, and what you enter here:
subjects, weekly goals, study sessions and notes.

**What isn't stored in the study database:** your name, email address and Google password. Google
handles the sign-in. Your email is only used to show which account you're signed in with.

**Where it is kept:** in a database hosted by Supabase. The app itself runs on Streamlit
Community Cloud. Both companies have their own privacy policies.

**Who can see it:** other people using the app can't. The person who runs the app has
access to the database, so don't put anything sensitive in your notes.

**Cookies:** a cookie keeps you signed in. Signing out removes it.

**Deleting it:** open Account and choose "Delete my data". It is removed from the database
straight away.
""")
