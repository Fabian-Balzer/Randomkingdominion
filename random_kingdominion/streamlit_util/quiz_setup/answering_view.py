"""The inputs for answering a round, and the plot of the selected qualities."""

import random
from collections.abc import Mapping
from typing import cast

import matplotlib.pyplot as plt
import streamlit as st

from ...constants import PATH_ASSETS
from ...utils import get_quality_icon_fpath
from ..image_util import st_plot_kingdom_qualities
from .display_util import get_quality_label
from .persistence import persist_quiz_run
from .run_state import QuizAnswers, QuizPhase, QuizRunState
from .scoring import (
    QUIZ_QUALITY_NAMES,
    BuyAvailability,
    get_kingdom_solution,
    score_quiz_round,
)
from .util import (
    QUIZ_BUY_ANSWER_KEY,
    get_quality_answer_key,
    load_quiz_widget_value,
    save_quiz_widget_value,
)

_QUALITY_OPTIONS = ["0", ":star:", "1", "2", "3", "4"]


def st_build_buy_selection() -> None:
    c = st.container(border=True)
    c.segmented_control(
        "Buy Availability",
        ["yes", "maybe", "no"],
        selection_mode="single",
        key=load_quiz_widget_value(st.session_state, QUIZ_BUY_ANSWER_KEY),
        format_func=str.capitalize,
        on_change=save_quiz_widget_value,
        args=(st.session_state, QUIZ_BUY_ANSWER_KEY),
        width="stretch",
    )


def st_build_qualities_selection() -> None:
    for quality in QUIZ_QUALITY_NAMES:
        answer_key = get_quality_answer_key(quality)
        cols = st.columns([1, 8])
        with cols[0]:
            st.image(get_quality_icon_fpath(quality), width="stretch")

        with cols[1]:
            st.segmented_control(
                get_quality_label(quality),
                _QUALITY_OPTIONS,
                key=load_quiz_widget_value(st.session_state, answer_key),
                on_change=save_quiz_widget_value,
                args=(st.session_state, answer_key),
                width="stretch",
                label_visibility="collapsed",
                help=f"Select {get_quality_label(quality)} quality value",
                # Directly in a column, the options would otherwise stay on one
                # scrolling row (Streamlit >= 1.63) and could hide the 4
                wrap=True,
            )


def _show_selected_buy_icon(buy_str: BuyAvailability | None) -> None:
    if not buy_str:
        st.caption("No buy option selected")
        return
    cont = st.container(horizontal=True, horizontal_alignment="center")
    fpath = PATH_ASSETS.joinpath(f"icons/qualities/buys_icon_{buy_str}.png")
    cont.image(fpath, caption="Selected", width=60)


def _to_val(s: str | None) -> float | None:
    if s is None:
        return None
    if s == ":star:":
        return 0.5
    return float(s)


def _get_selected_quality_values() -> dict[str, float | None]:
    """Returns the selected value for each quality, with None for unselected qualities."""
    return {
        q: _to_val(st.session_state.get(get_quality_answer_key(q)))
        for q in QUIZ_QUALITY_NAMES
    }


def _get_selected_buy_availability() -> BuyAvailability | None:
    return st.session_state.get(QUIZ_BUY_ANSWER_KEY)


def _get_complete_answers() -> QuizAnswers | None:
    """Returns the current answers, or None if anything is still unanswered."""
    quality_values = _get_selected_quality_values()
    buy_str = _get_selected_buy_availability()
    if buy_str is None or any(v is None for v in quality_values.values()):
        return None
    return QuizAnswers(cast(dict[str, float], quality_values), buy_str)


def plot_qualities(run_state: QuizRunState) -> None:
    submitted = run_state.submitted_answers
    if run_state.phase is QuizPhase.SOLUTION and submitted is not None:
        user_values: Mapping[str, float | None] = submitted.quality_values
        buy_str = submitted.buy_availability
        linecolor = "darkred"
    else:
        user_values = _get_selected_quality_values()
        buy_str = _get_selected_buy_availability()
        linecolor = "darkred" if _get_complete_answers() is not None else "gray"
    fig = st_plot_kingdom_qualities(
        {q: v or 0.0 for q, v in user_values.items()}, linecolor=linecolor
    )
    if run_state.phase is QuizPhase.SOLUTION:
        solution = get_kingdom_solution(run_state.current_kingdom)
        fig = st_plot_kingdom_qualities(
            dict(solution.quality_values),
            fig.axes[0],
            buy_str=solution.buy_availability,
        )
    st.text(
        (
            "Your Estimate [RED] vs. Solution [BLUE]"
            if run_state.phase is QuizPhase.SOLUTION
            else "Your Estimated Qualities"
        ),
        help="The qualities you selected for this kingdom in gray (as long as you aren't finished), then in red. Once the solution is shown, the actual qualities are shown in blue.",
    )
    with st.container(horizontal=True, horizontal_alignment="center"):
        st.pyplot(fig, True, width=320)
    plt.close(fig)
    # While answering, the Buy selection itself shows the choice already
    if run_state.phase is QuizPhase.SOLUTION:
        _show_selected_buy_icon(buy_str)


def build_submit_button(run_state: QuizRunState) -> None:
    answers = _get_complete_answers()
    num_answered = sum(v is not None for v in _get_selected_quality_values().values())
    num_answered += _get_selected_buy_availability() is not None
    num_questions = len(QUIZ_QUALITY_NAMES) + 1
    label = "Show Solution"
    if answers is None:
        label += f" ({num_answered}/{num_questions} answered)"
    clicked = st.button(
        label,
        type="primary",
        width="stretch",
        disabled=answers is None,
        help="Select Buy availability and one value for all qualities to unlock the solution.",
    )
    if clicked and answers is not None:
        _submit_answers(run_state, answers)


def _submit_answers(run_state: QuizRunState, answers: QuizAnswers) -> None:
    score = score_quiz_round(
        answers.quality_values, answers.buy_availability, run_state.current_kingdom
    )
    if run_state.submit_round(answers, score):
        persist_quiz_run(st.session_state, run_state)
    st.rerun(scope="app")


def build_random_answers_button(run_state: QuizRunState) -> None:
    """Debug only: skip straight to the score screen."""
    if st.button("🐞 Submit random answers", width="stretch"):
        quality_values = {
            q: cast(float, _to_val(random.choice(_QUALITY_OPTIONS)))
            for q in QUIZ_QUALITY_NAMES
        }
        buy = cast(BuyAvailability, random.choice(["yes", "maybe", "no"]))
        _submit_answers(run_state, QuizAnswers(quality_values, buy))
