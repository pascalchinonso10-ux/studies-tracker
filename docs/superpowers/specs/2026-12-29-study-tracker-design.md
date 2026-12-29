# Study tracker: design

Status: approved in conversation on 2026-12-29. Layout reference: `wireframe.html`.

## Intent

A personal tracker for logging study time and seeing progress against weekly goals.
The user has not said what prompted it (exam, habit or learning project), so nothing
here assumes one.

## Goals

- **Log:** pick a subject, then run a start/stop timer or type in minutes. Optional note.
  Recent sessions can be edited or deleted.
- **Dashboard:** today's time, this week's time against the goal, streak, hours per subject.
- **Subjects:** add, edit, archive and restore subjects, each with a weekly goal in hours.

## Non-goals for the first version

Login, multiple users, reminders, phone app.

## Anti-goal

Logging a session must not be slow enough to put the user off doing it daily.

## Rules

Agreed:
- A day with at least one session counts towards the streak.

Builder's calls, open to correction:
- Weeks start on Monday.
- The overall weekly goal is the sum of active subjects' goals.
- If nothing is logged yet today, the streak still stands from yesterday. It resets after
  a full missed day.
- Archiving hides a subject from the Log page but keeps its past sessions in totals.
- Sessions are stored in whole minutes, minimum 1. A timed session belongs to the day it started.
- A running timer's start time is saved in the database, so refreshing the page doesn't lose it.

## Constraints

Runs locally in a browser on Windows 11 with Python 3.14. Data stays in one local file.

## Approaches

- **Streamlit + SQLite (chosen):** all Python, quickest route to forms and charts. Less control
  over the exact look. Proposed to the user and accepted.
- **Flask + HTML templates:** full control of the look, but needs HTML, CSS and JavaScript.
- **Desktop app (Tkinter):** no browser needed, but charts and layout take more work.

Supporting tools: Streamlit's built-in charts, pytest, Git.

## Left to the builder

File layout, function names, database schema, wording of messages and empty states.
