from pathlib import Path

from streamlit.testing.v1 import AppTest


def test_app_opens_on_log_page(conn):
    at = AppTest.from_file(str(Path(__file__).parent.parent / "main.py"), default_timeout=30).run()
    assert not at.exception
    assert at.title[0].value == "Log a session"
