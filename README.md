# Study tracker

Log study sessions and see your progress against weekly goals. Runs on your own computer.

Run these in PyCharm's terminal, from the project folder.

**Install (once)**

    .venv\Scripts\python -m pip install -r requirements.txt

**Start**

    .venv\Scripts\python -m streamlit run main.py

It opens in your browser. Press Ctrl+C in the terminal to stop it.

The app has no login. On a new computer, stop other devices on the network opening it by
creating `.streamlit/config.toml` with:

    [server]
    address = "localhost"

That file isn't in Git because the setting is wrong for online hosting. Without it, the
app won't open unless sign-in is set up.

**Run the tests**

    .venv\Scripts\python -m pytest

**Back up**

Your data is in `data/study.db`. Stop the app, then copy that file somewhere safe.

## Put it online

Online, people sign in with Google and each person sees only their own data, which is kept in a
Postgres database such as Supabase. Paste these into the app's **Secrets** on Streamlit
Community Cloud, never into the code:

    [database]
    url = "postgresql://..."

    [auth]
    redirect_uri = "https://YOUR-APP.streamlit.app/oauth2callback"
    cookie_secret = "a long random value"
    client_id = "from Google"
    client_secret = "from Google"
    server_metadata_url = "https://accounts.google.com/.well-known/openid-configuration"

Add the same `redirect_uri` to the Google client. If either section is missing, the app shows
a "not set up yet" message instead of opening.
