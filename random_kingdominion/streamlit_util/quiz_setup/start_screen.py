"""The start screen of the quiz: the selection of mode, difficulty and kingdom
pool."""

from typing import TypeVar

import streamlit as st

from .explanations import st_build_explanation_section
from .kingdom_pool import (
    QUIZ_DEFAULT_EXPANSIONS,
    QUIZ_EXPANSION_OPTIONS,
    QuizKingdomPool,
    QuizPoolSource,
    count_available_kingdoms,
    sort_expansions,
)
from .run_actions import start_new_run
from .run_state import QuizDifficulty, QuizMode
from .util import (
    QUIZ_DIFFICULTY_KEY,
    QUIZ_EXPANSIONS_KEY,
    QUIZ_MODE_KEY,
    QUIZ_POOL_SOURCE_KEY,
    load_quiz_widget_value,
    save_quiz_widget_value,
)

_E = TypeVar("_E", QuizMode, QuizDifficulty, QuizPoolSource)


def _get_durable_selection(key: str, enum_cls: type[_E], default: _E) -> _E:
    try:
        return enum_cls(st.session_state.get(key, default))
    except ValueError:
        return default


def _get_selected_mode() -> QuizMode:
    return _get_durable_selection(QUIZ_MODE_KEY, QuizMode, QuizMode.PRACTICE)


def _get_selected_difficulty() -> QuizDifficulty:
    return _get_durable_selection(
        QUIZ_DIFFICULTY_KEY, QuizDifficulty, QuizDifficulty.OPEN_BOOK
    )


# The ids are unique across the enums, so one lookup serves all selections
_OPTION_LABELS = {
    option.value: option.label
    for enum_cls in (QuizMode, QuizDifficulty, QuizPoolSource)
    for option in enum_cls
}


def _get_option_label(option_id: str) -> str:
    # Module-level instead of a lambda, as session state has to stay picklable
    return _OPTION_LABELS[option_id]


def _build_enum_selection(
    label: str, enum_cls: type[_E], durable_key: str, default: _E
) -> None:
    """Build a required segmented control whose choice survives the widget not being
    rendered (e.g. during a round)."""
    # Only the plain ids go into session state: pickle stores enum members by
    # reference, which fails once Streamlit reloads their module after a code change
    # (the member in session state then belongs to the old class).
    st.session_state[durable_key] = _get_durable_selection(
        durable_key, enum_cls, default
    ).value
    st.segmented_control(
        label,
        [option.value for option in enum_cls],
        format_func=_get_option_label,
        selection_mode="single",
        required=True,
        width="stretch",
        key=load_quiz_widget_value(st.session_state, durable_key),
        on_change=save_quiz_widget_value,
        args=(st.session_state, durable_key),
        help="\\\n".join([option.get_description() for option in enum_cls]),
        # Mode and difficulty are directly in columns, where the options would
        # otherwise stay on one scrolling row (Streamlit >= 1.63)
        wrap=True,
    )


def _get_selected_pool_source() -> QuizPoolSource:
    return _get_durable_selection(
        QUIZ_POOL_SOURCE_KEY, QuizPoolSource, QuizPoolSource.RANDOM
    )


def _get_selected_expansions() -> tuple[str, ...]:
    selected = st.session_state.get(QUIZ_EXPANSIONS_KEY, QUIZ_DEFAULT_EXPANSIONS)
    if not isinstance(selected, (list, tuple)):
        return QUIZ_DEFAULT_EXPANSIONS
    return sort_expansions(selected)


def _get_selected_pool() -> QuizKingdomPool:
    return QuizKingdomPool(_get_selected_pool_source(), _get_selected_expansions())


_EXPANSION_SHORTCUTS: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    ("Select all", "✅", QUIZ_EXPANSION_OPTIONS),
    ("Clear selection", "❌", ()),
    (
        "Select all except 1E",
        "☑️",
        tuple(exp for exp in QUIZ_EXPANSION_OPTIONS if "1E" not in exp),
    ),
)


def _build_expansion_toggle_row() -> None:
    """The same shortcuts as in the randomizer's expansion selection."""
    # Handled inline instead of in on_click callbacks: those can fire on the first
    # rerun of a round in AppTest, which keeps the start screen's buttons from the
    # run interrupted by st.rerun() (see the conftest of the tests).
    for col, (label, icon, expansions) in zip(st.columns(3), _EXPANSION_SHORTCUTS):
        # wrap=True: labels of buttons directly in columns are cut off otherwise
        if col.button(label, width="stretch", icon=icon, wrap=True):
            st.session_state[QUIZ_EXPANSIONS_KEY] = list(expansions)
            # Rerun, so that the count in the expander's label is updated as well
            st.rerun(scope="app")


def _build_expansion_selection() -> None:
    """The expansions the kingdoms may use, for random and curated pools alike.
    Independent of the randomizer's expansion selection."""
    selected = _get_selected_expansions()
    st.session_state[QUIZ_EXPANSIONS_KEY] = list(selected)
    label = (
        f"Your expansions ({len(selected)} of {len(QUIZ_EXPANSION_OPTIONS)} selected)"
    )
    # A key, so that the expander stays open when the count in its label changes
    with st.expander(label, key="quiz_expansions_expander"):
        _build_expansion_toggle_row()
        st.pills(
            "Expansions",
            QUIZ_EXPANSION_OPTIONS,
            selection_mode="multi",
            key=load_quiz_widget_value(st.session_state, QUIZ_EXPANSIONS_KEY),
            on_change=save_quiz_widget_value,
            args=(st.session_state, QUIZ_EXPANSIONS_KEY),
            label_visibility="collapsed",
            width="stretch",
            wrap=True,
        )


def _build_pool_availability(pool: QuizKingdomPool, mode: QuizMode) -> bool:
    """Show how many kingdoms the pool has, and whether that's enough for the mode.
    Returns whether the quiz can be started."""
    if not pool.expansions:
        st.warning("No expansions selected! Please select at least one expansion.")
        return False
    # Only shown if it takes a while, i.e. the first time a curated pool is loaded on
    # this server; afterwards the pool is cached for all sessions
    with st.spinner(f"Loading the {pool.source.label} kingdoms..."):
        num_available = count_available_kingdoms(pool)
    if num_available is None:
        st.caption(f"✔ Random kingdoms from {pool.expansion_summary}.")
        return True
    if num_available >= mode.round_count:
        st.caption(
            f"✔ {num_available} {pool.source.label} kingdoms use only your expansions."
        )
        return True
    kingdoms = "kingdom uses" if num_available == 1 else "kingdoms use"
    advice = "select more expansions or choose another pool."
    if mode is QuizMode.RUN:
        advice = "select more expansions, switch to Practice, or choose another pool."
    st.warning(
        f"Only {num_available} {pool.source.label} {kingdoms} only your expansions, "
        + f"but a {mode.label} needs {mode.round_count}. Please {advice}"
    )
    return False


def build_mode_navigation() -> None:
    st_build_explanation_section()
    settings = st.container(border=True)
    col0, col1 = settings.columns([1, 2])
    with col0:
        _build_enum_selection("Quiz Mode", QuizMode, QUIZ_MODE_KEY, QuizMode.PRACTICE)
    with col1:
        _build_enum_selection(
            "Difficulty",
            QuizDifficulty,
            QUIZ_DIFFICULTY_KEY,
            QuizDifficulty.OPEN_BOOK,
        )
    mode = _get_selected_mode()
    with settings:
        st.caption(mode.get_description(include_name=False))
        _build_enum_selection(
            "Kingdom Pool", QuizPoolSource, QUIZ_POOL_SOURCE_KEY, QuizPoolSource.RANDOM
        )
        _build_expansion_selection()
        pool = _get_selected_pool()
        can_start = _build_pool_availability(pool, mode)
    if mode is QuizMode.PRACTICE:
        button_label = "Start Practice"
    else:
        button_label = f"Start {mode.round_count} Kingdom Run"

    if st.button(button_label, type="primary", width="stretch", disabled=not can_start):
        start_new_run(mode, _get_selected_difficulty(), pool)
