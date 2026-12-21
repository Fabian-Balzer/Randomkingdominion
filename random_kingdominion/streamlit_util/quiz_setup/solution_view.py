"""The score and the solution breakdown of an answered round."""

import matplotlib.pyplot as plt
import streamlit as st

from ...utils.plotting import DOM_BEIGE
from ..quality_display import EMOJI_DICT
from .display_util import build_settings_badges, get_kingdom_title, get_quality_label
from .explanations import get_feedback_text
from .kingdom_pool import draw_quiz_kingdom
from .persistence import persist_quiz_run
from .run_actions import start_new_run
from .run_state import QuizAnswers, QuizMode, QuizRunState
from .scoring import (
    BUY_POINTS,
    EXACT_QUALITY_POINTS,
    MAX_ROUND_SCORE,
    QUIZ_QUALITY_NAMES,
    SCORE_BANDS,
    get_buy_points,
    get_kingdom_solution,
    get_quality_points,
    get_score_band,
)
from .util import reset_quiz_answers

_BUY_EXPLANATIONS = {
    "yes": "unconditional +Buy available",
    "maybe": "only conditional +Buy",
    "no": "no +Buy",
}


def plot_score_bar(score: float):
    """A vertical bar of the score bands: the achieved part in full colour, the rest
    faded, and a marker at the score."""
    fig, ax = plt.subplots(figsize=(0.2, 1))
    band_ends = [band.bar_start for band in SCORE_BANDS[1:]] + [MAX_ROUND_SCORE]
    for band, end in zip(SCORE_BANDS, band_ends):
        start = band.bar_start
        ax.bar(0, end - start, bottom=start, color=band.color, width=0.5, alpha=0.25)
        if score > start:
            ax.bar(
                0, min(end, score) - start, bottom=start, color=band.color, width=0.5
            )
    ax.bar(
        0, MAX_ROUND_SCORE, color="none", edgecolor="#333333", width=0.5, linewidth=0.6
    )
    # Not clipped, so that the marker stays fully visible for a perfect score
    ax.plot(
        [-0.4, 0.4],
        [score, score],
        color="#222222",
        linewidth=5,
        solid_capstyle="butt",
        clip_on=False,
    )
    ax.set_xlim(-0.5, 0.5)
    ax.set_ylim(0, MAX_ROUND_SCORE)
    ax.set_xticks([])
    ax.set_yticks(list(range(0, MAX_ROUND_SCORE + 1, 3)))
    for spine in ax.spines.values():
        spine.set_visible(False)
    fig.subplots_adjust(left=0.05, right=0.95, top=1, bottom=0)
    fig.set_facecolor(DOM_BEIGE)
    ax.set_facecolor(DOM_BEIGE)
    return fig


def solution_section(run_state: QuizRunState) -> None:
    score = run_state.round_score or 0.0
    band = get_score_band(score)
    text_col, bar_col = st.columns([3, 1], vertical_alignment="center")
    with text_col:
        st.markdown(
            f"<h2 style='color: {band.color};'>Score: {score:g}/{MAX_ROUND_SCORE}</h2>{band.message}",
            unsafe_allow_html=True,
        )
        build_settings_badges(run_state)
        if title := get_kingdom_title(run_state, run_state.current_kingdom):
            st.markdown(title)
    fig = plot_score_bar(score)
    bar_col.pyplot(fig, True, width="content")
    plt.close(fig)


def _get_points_icon(points: float, max_points: float) -> str:
    if points == max_points:
        return "✅"
    return "🟡" if points > 0 else "❌"


def build_solution_breakdown(answers: QuizAnswers, kingdom_str: str) -> None:
    """Show a table of how each quality's total came together, next to the answers."""
    solution = get_kingdom_solution(kingdom_str)
    header = [
        "",
        "Quality",
        "You",
        "Solution",
        "Points",
        "Contributing CSOs",
        "Calculation",
    ]
    rows = [header, [":-:", "---", ":-:", ":-:", ":-:", "---", "---"]]
    for q in QUIZ_QUALITY_NAMES:
        user_val = answers.quality_values[q]
        real_val = solution.quality_values[q]
        points = get_quality_points(user_val, real_val)
        contributions = ", ".join(
            f"{name} ({val:g})" for name, val in solution.contributions[q]
        )
        rows.append(
            [
                _get_points_icon(points, EXACT_QUALITY_POINTS),
                f"{EMOJI_DICT[q]} {get_quality_label(q)}",
                f"{user_val:g}",
                f"**{real_val:g}**",
                f"{points:g}/{EXACT_QUALITY_POINTS}",
                contributions or "–",
                "; ".join(solution.aggregation_steps[q]),
            ]
        )
    buy_points = get_buy_points(answers.buy_availability, solution.buy_availability)
    buy_sources = ", ".join(
        name + (" (conditional)" if is_conditional else "")
        for name, is_conditional in solution.buy_sources
    )
    rows.append(
        [
            _get_points_icon(buy_points, BUY_POINTS),
            "🛒 Buy",
            answers.buy_availability.capitalize(),
            f"**{solution.buy_availability.capitalize()}**",
            f"{buy_points:g}/{BUY_POINTS}",
            buy_sources or "–",
            _BUY_EXPLANATIONS[solution.buy_availability],
        ]
    )
    st.markdown("\n".join("| " + " | ".join(row) + " |" for row in rows))
    st.caption(
        "A value of 0.5 corresponds to :star: in the selection.\n'4×1 → 1×2' means that four CSOs with a value of 1 count as one with a value of 2; see *Quality Calculation Details* at the top for the full rules.\n"
        + get_feedback_text()
    )


def advance_or_restart(run_state: QuizRunState) -> None:
    is_last_round = run_state.current_round_index + 1 == run_state.round_count
    if run_state.mode is QuizMode.PRACTICE:
        label = "Practice Another Kingdom"
    elif is_last_round:
        label = "View Run Summary"
    else:
        label = "Next Kingdom"

    if not st.button(label, type="primary", width="stretch"):
        return
    if run_state.mode is QuizMode.PRACTICE:
        start_new_run(QuizMode.PRACTICE, run_state.difficulty, run_state.pool)
        return
    next_kingdom = (
        ""
        if is_last_round
        else draw_quiz_kingdom(run_state.pool, exclude=run_state.used_kingdoms)
    )
    run_state.advance_round(next_kingdom)
    persist_quiz_run(st.session_state, run_state)
    reset_quiz_answers(st.session_state, QUIZ_QUALITY_NAMES)
    st.rerun(scope="app")
