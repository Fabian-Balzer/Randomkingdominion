"""Keeps the Oracle's URL in step with the kingdom shown, so that it can be shared,
bookmarked and reloaded."""

import streamlit as st

from ...kingdom import Kingdom
from ...utils.kingdom_links import (
    DAILY_NAME_SUFFIX,
    DAILY_URL_PARAM,
    KINGDOM_URL_PARAM,
    get_oracle_url_params,
)
from .data_preparation import get_existing_kingdoms
from .util import ORACLE_INPUT_KEY, show_stored_kingdom

_UNKNOWN_DAILY_KEY = "oracle_unknown_daily"
# The input and the URL parameters at the end of the last run
_LAST_INPUT_KEY = "oracle_last_input"
_LAST_PARAMS_KEY = "oracle_last_url_params"


def _is_url_newer_than_input() -> bool:
    """Whether the page was just opened, or the browser's back or forward button was
    used: that changes the URL, but not the input. Following only the input instead
    would write its URL again, and the back button would get stuck on this page."""
    if ORACLE_INPUT_KEY not in st.session_state:
        return True
    is_input_unchanged = st.session_state[ORACLE_INPUT_KEY] == st.session_state.get(
        _LAST_INPUT_KEY
    )
    last_params = st.session_state.get(_LAST_PARAMS_KEY)
    return is_input_unchanged and st.query_params.to_dict() != last_params


def load_kingdom_from_url() -> None:
    """Show the kingdom of the URL if the user followed a link or navigated."""
    if not _is_url_newer_than_input():
        return
    st.session_state.pop(_UNKNOWN_DAILY_KEY, None)
    st.session_state[ORACLE_INPUT_KEY] = st.query_params.get(
        KINGDOM_URL_PARAM, ""
    ).strip()
    date = st.query_params.get(DAILY_URL_PARAM, "").strip()
    if st.session_state[ORACLE_INPUT_KEY] or not date:
        return
    df = get_existing_kingdoms("TGG Dailies")
    dailies = df[df["name"] == date]
    if dailies.empty:
        st.session_state[_UNKNOWN_DAILY_KEY] = date
        return
    show_stored_kingdom(Kingdom.from_dict(dailies.iloc[0].to_dict()), DAILY_NAME_SUFFIX)


def update_url(k: Kingdom) -> None:
    """Write the shown kingdom to the URL or explain an unknown Daily."""
    kingdom_input = st.session_state[ORACLE_INPUT_KEY]
    if kingdom_input == "" and _UNKNOWN_DAILY_KEY in st.session_state:
        # In backticks, as anything may be in the link
        date = st.session_state[_UNKNOWN_DAILY_KEY].replace("`", "")
        st.warning(f"There's no Daily for `{date}` (yet). Dates look like 2026-12-21.")
    else:
        params = get_oracle_url_params(kingdom_input.strip(), k.name)
        if st.query_params.to_dict() != params:
            st.query_params.from_dict(params)
    st.session_state[_LAST_INPUT_KEY] = kingdom_input
    st.session_state[_LAST_PARAMS_KEY] = st.query_params.to_dict()
