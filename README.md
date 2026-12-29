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

That file isn't in Git because the setting is wrong for online hosting.

**Run the tests**

    .venv\Scripts\python -m pytest

**Back up**

Your data is in `data/study.db`. Stop the app, then copy that file somewhere safe.
