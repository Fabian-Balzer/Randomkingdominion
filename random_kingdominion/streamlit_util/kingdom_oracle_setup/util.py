import streamlit as st

from ...kingdom import Kingdom

ORACLE_INPUT_KEY = "oracle_kingdom_input"


def show_stored_kingdom(kingdom: Kingdom, name_extra: str = "") -> None:
    """Put a stored kingdom into the Oracle's input, and remember its name and notes,
    which the kingdom string in the input doesn't have."""
    kingdom_str = kingdom.get_dombot_csv_string()
    if name_extra != "":
        kingdom.name += f" [{name_extra}]"
    st.session_state[ORACLE_INPUT_KEY] = kingdom_str
    st.session_state["kingdom_name"] = kingdom.name
    st.session_state["kingdom_notes"] = kingdom.notes
    st.session_state["existing_selected_kingdom_str"] = kingdom_str
