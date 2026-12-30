"""Who is using the app, and where their data lives.

local   this computer only, no sign-in, data in a local file
online  Google sign-in, data in Postgres
closed  neither is safely set up, so nothing is shown"""

import streamlit as st

import store


def choose_mode(secrets, server_address: str | None) -> str:
    if "auth" in secrets:
        url = secrets.get("database", {}).get("url", "")
        return "online" if url.startswith(("postgresql://", "postgres://")) else "closed"
    # Without sign-in, everyone who can reach the app shares one log.
    return "local" if server_address in ("localhost", "127.0.0.1", "::1") else "closed"


def _secrets() -> dict:
    try:
        return st.secrets.to_dict()
    except FileNotFoundError:
        return {}


def mode() -> str:
    return choose_mode(_secrets(), st.get_option("server.address"))


def database_url() -> str | None:
    return _secrets()["database"]["url"]


def signed_in_id() -> str | None:
    return f"google:{st.user['sub']}" if st.user.is_logged_in else None


def connect() -> store.Db:
    """Open the current person's data. Raises rather than ever guessing who they are."""
    current = mode()
    if current == "local":
        return store.connect()
    user = signed_in_id() if current == "online" else None
    if not user:
        raise PermissionError("Sign in first.")
    return store.connect(user, database_url())
