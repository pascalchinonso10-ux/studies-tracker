from contextlib import closing

import pandas as pd
import streamlit as st

import account
import localtime
import stats
import store

with closing(account.connect()) as conn:
    subjects = store.list_subjects(conn)
    sessions = store.list_sessions(conn)

today = localtime.today()
week = stats.week_sessions(sessions, today)
done = sum(s.minutes for s in week)
goal = stats.goal_minutes(subjects)
streak = stats.streak(sessions, today)

st.title("Dashboard", anchor=False)
cols = st.columns(3)
cols[0].metric("Today", stats.format_minutes(stats.minutes_on(sessions, today)), border=True)
cols[1].metric(
    "This week", f"{stats.format_minutes(done)} / {stats.format_minutes(goal)}", border=True
)
cols[2].metric("Streak", f"{streak} day" if streak == 1 else f"{streak} days", border=True)

if goal:
    st.progress(stats.progress(done, goal), text=f"Weekly goal: {done / goal:.0%}")

st.subheader("Hours per subject this week", anchor=False)
if week:
    totals = stats.minutes_by_subject(week)
    chart = pd.DataFrame({"Subject": totals.keys(), "Hours": [m / 60 for m in totals.values()]})
    st.bar_chart(chart, x="Subject", y="Hours", horizontal=True, sort="-Hours")
else:
    st.info("No study logged this week yet.")
