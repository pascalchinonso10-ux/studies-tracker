# Study tracker

Log study sessions and see your progress against weekly goals. Runs on your own computer.

Run these in PyCharm's terminal, from the project folder.

**Install (once)**

    .venv\Scripts\python -m pip install -r requirements.txt

**Start**

    .venv\Scripts\python -m streamlit run main.py

It opens in your browser. Press Ctrl+C in the terminal to stop it.

**Run the tests**

    .venv\Scripts\python -m pytest

**Back up**

Your data is in `data/study.db`. Stop the app, then copy that file somewhere safe.
