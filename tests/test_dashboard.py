from datetime import date

from store import add_session, add_subject


def metrics(at):
    return [m.value for m in at.metric]


def test_empty(open_page):
    at = open_page("dashboard")
    assert metrics(at) == ["0m", "0m / 0m", "0 days"]
    assert at.info[0].value == "No study logged this week yet."


def test_with_session(conn, open_page):
    add_session(conn, add_subject(conn, "Maths", 10), date.today(), 80)
    assert metrics(open_page("dashboard")) == ["1h 20m", "1h 20m / 10h", "1 day"]


def test_zero_goal(conn, open_page):
    add_session(conn, add_subject(conn, "Maths", 0), date.today(), 30)
    assert metrics(open_page("dashboard"))[1] == "30m / 0m"
