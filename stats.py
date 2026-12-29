"""Pure calculations over study sessions."""

from datetime import date, timedelta

from store import Session, Subject


def minutes_on(sessions: list[Session], day: date) -> int:
    return sum(s.minutes for s in sessions if s.day == day)


def week_sessions(sessions: list[Session], today: date) -> list[Session]:
    monday = today - timedelta(days=today.weekday())
    return [s for s in sessions if monday <= s.day < monday + timedelta(days=7)]


def minutes_by_subject(sessions: list[Session]) -> dict[str, int]:
    totals: dict[str, int] = {}
    for s in sessions:
        totals[s.subject] = totals.get(s.subject, 0) + s.minutes
    return dict(sorted(totals.items(), key=lambda item: -item[1]))


def streak(sessions: list[Session], today: date) -> int:
    days = {s.day for s in sessions}
    # Today isn't over, so an empty today doesn't break the streak.
    day = today if today in days else today - timedelta(days=1)
    count = 0
    while day in days:
        count += 1
        day -= timedelta(days=1)
    return count


def goal_minutes(subjects: list[Subject]) -> int:
    return round(sum(s.goal_hours for s in subjects if not s.archived) * 60)


def progress(done: int, goal: int) -> float:
    return min(done / goal, 1.0) if goal else 0.0


def format_minutes(minutes: int) -> str:
    hours, rest = divmod(minutes, 60)
    if not hours:
        return f"{rest}m"
    return f"{hours}h {rest}m" if rest else f"{hours}h"
