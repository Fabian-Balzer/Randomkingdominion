"""Small display helpers shared by several parts of the quiz page."""

import streamlit as st

from .kingdom_pool import get_curated_kingdom_name
from .run_state import QuizRunState


def get_quality_label(quality: str) -> str:
    return "Alt-VP" if quality == "altvp" else quality.capitalize()


def build_settings_badges(run_state: QuizRunState) -> None:
    """Show the mode, difficulty and kingdom pool, and flag whether quality hints
    were shown."""
    with st.container(horizontal=True):
        st.badge(run_state.mode.label, color="gray")
        st.badge(run_state.difficulty.label, color="gray")
        st.badge(run_state.pool.label, color="gray")
        if run_state.difficulty.shows_hints:
            st.badge("Quality hints shown", icon="💡", color="orange")


def get_kingdom_title(run_state: QuizRunState, kingdom_str: str) -> str | None:
    """The name of a curated kingdom, to be shown once it's solved."""
    name = get_curated_kingdom_name(run_state.pool, kingdom_str)
    if name is None:
        return None
    return run_state.pool.source.get_kingdom_name_label(name)


def format_duration(seconds: float) -> str:
    minutes, seconds = divmod(int(seconds), 60)
    return f"{minutes:02d}:{seconds:02d}"
