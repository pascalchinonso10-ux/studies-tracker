"""The current time where the user is, which may not be where the app is hosted."""

from datetime import date, datetime
from zoneinfo import ZoneInfo

import streamlit as st


def now_in(zone: str | None) -> datetime:
    try:
        return datetime.now(ZoneInfo(zone))
    except (TypeError, ValueError, KeyError, OSError):  # missing or unknown zone
        return datetime.now().astimezone()


def now() -> datetime:
    return now_in(st.context.timezone)


def today() -> date:
    return now().date()
