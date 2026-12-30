# Accounts and online storage: design

Agreed 2026-12-30: other people can use the tracker; anyone with the link and a Google account may join.

## What people get
- Sign in with Google, then the same Log, Dashboard and Subjects pages with their own data only.
- An Account page to sign out or delete everything they have stored, and a Privacy page.
- On the owner's own computer, without sign-in configured, the app works as before from `data/study.db`.

## Rules
- Every query is limited to the signed-in user, and the database itself refuses a session or timer
  that points at another user's subject.
- Only Google's account ID is stored. Email addresses are shown on the Account page, never saved.
- Fail closed: without sign-in configured, the app opens only when the server accepts connections
  from this computer alone (`server.address = "localhost"`).
- Limits per person: 100 subjects, 20,000 sessions, 80-character names, 500-character notes.
- Tables live in a Postgres schema called `study`, which Supabase's public web API doesn't expose.

## Approaches
- **Google sign-in through `st.login`, Supabase Postgres, SQLAlchemy (chosen):** no passwords to
  look after; the same queries run on SQLite and Postgres.
- Own usernames and passwords: storing and resetting passwords is a needless risk.
- One copy of the app per person: no accounts, but everyone has to install Python.

## Upgrading an existing local file
A copy is saved as `study.before-accounts.db` first; the change then happens in one transaction.
