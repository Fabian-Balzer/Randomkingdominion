"""The summary of a finished run."""

import pandas as pd
import streamlit as st

from ..quality_display import EMOJI_DICT
from .display_util import (
    build_settings_badges,
    format_duration,
    get_kingdom_title,
    get_quality_label,
)
from .kingdom_pool import get_curated_kingdom_name
from .run_actions import start_new_run
from .run_state import QuizRunState
from .scoring import (
    BUY_POINTS,
    EXACT_QUALITY_POINTS,
    MAX_ROUND_SCORE,
    QUIZ_QUALITY_NAMES,
    get_buy_points,
    get_kingdom_solution,
    get_quality_points,
)
from .share_section import build_share_section
from .solution_view import build_solution_breakdown


def _get_kingdom_summary(kingdom_str: str) -> str:
    solution = get_kingdom_solution(kingdom_str)
    summary = ", ".join(solution.card_names)
    if solution.landscape_names:
        summary += " | " + ", ".join(solution.landscape_names)
    return summary


def _build_round_table(run_state: QuizRunState) -> None:
    rows = [
        {
            "Round": r.round_index + 1,
            "Score": r.score,
            "Time": format_duration(r.elapsed_time),
            "Kingdom": _get_kingdom_summary(r.kingdom),
            **(
                {"Name": get_curated_kingdom_name(run_state.pool, r.kingdom) or "–"}
                if run_state.pool.source.is_curated
                else {}
            ),
        }
        for r in run_state.completed_rounds
    ]
    st.dataframe(
        pd.DataFrame(rows),
        hide_index=True,
        column_config={
            "Round": st.column_config.NumberColumn("Round", width="small"),
            "Score": st.column_config.ProgressColumn(
                "Score", min_value=0, max_value=MAX_ROUND_SCORE, format="%g"
            ),
            "Time": st.column_config.TextColumn("Time", width="small"),
            "Kingdom": st.column_config.TextColumn("Kingdom (cards | landscapes)"),
        },
    )


def _build_quality_tendencies(run_state: QuizRunState) -> None:
    """Show per quality how often the answer was exact, and whether the user tends
    to over- or underestimate it."""
    rounds = run_state.completed_rounds
    rows = []
    for q in QUIZ_QUALITY_NAMES:
        offsets = [
            r.submitted_answers.quality_values[q]
            - get_kingdom_solution(r.kingdom).quality_values[q]
            for r in rounds
        ]
        rows.append(
            {
                "Quality": f"{EMOJI_DICT[q]} {get_quality_label(q)}",
                "Exact": f"{sum(o == 0 for o in offsets)}/{len(rounds)}",
                "Avg. points": sum(get_quality_points(o, 0) for o in offsets)
                / len(rounds),
                "Avg. offset": f"{sum(offsets) / len(rounds):+.1f}",
            }
        )
    buy_correct = sum(
        get_buy_points(
            r.submitted_answers.buy_availability,
            get_kingdom_solution(r.kingdom).buy_availability,
        )
        > 0
        for r in rounds
    )
    rows.append(
        {
            "Quality": "🛒 Buy",
            "Exact": f"{buy_correct}/{len(rounds)}",
            "Avg. points": buy_correct / len(rounds) * EXACT_QUALITY_POINTS,
            "Avg. offset": "–",
        }
    )
    st.dataframe(
        pd.DataFrame(rows),
        hide_index=True,
        column_config={
            "Avg. points": st.column_config.ProgressColumn(
                "Avg. points",
                min_value=0,
                max_value=EXACT_QUALITY_POINTS,
                format="%.1f",
                help=f"Average points per round, scaled to {EXACT_QUALITY_POINTS} (the Buy row is scaled down from {BUY_POINTS}).",
            ),
            "Avg. offset": st.column_config.TextColumn(
                "Avg. offset",
                help="Your answer minus the real value, on average. Positive values mean you tend to overestimate the quality, negative ones that you underestimate it.",
            ),
        },
    )


def _format_round_option(round_index: int) -> str:
    # Module-level instead of a lambda, as session state has to stay picklable
    return str(round_index + 1)


@st.fragment
def _build_round_details(run_state: QuizRunState) -> None:
    round_index = st.segmented_control(
        "Show the details of round",
        list(range(len(run_state.completed_rounds))),
        format_func=_format_round_option,
        default=0,
        required=True,
        key="quiz_summary_round",
        width="stretch",
    )
    completed_round = run_state.completed_rounds[round_index or 0]
    if title := get_kingdom_title(run_state, completed_round.kingdom):
        st.markdown(title)
    st.markdown(f"**Kingdom:** {_get_kingdom_summary(completed_round.kingdom)}")
    build_solution_breakdown(completed_round.submitted_answers, completed_round.kingdom)


def build_finished_summary(run_state: QuizRunState) -> None:
    st.subheader(f"{run_state.round_count} Kingdom Run Complete")
    build_settings_badges(run_state)
    st.caption(f"Kingdoms drawn from: {', '.join(run_state.pool.expansions)}")
    col1, col2, col3, col4 = st.columns(4)
    col1.metric(
        "Total Score",
        f"{run_state.cumulative_score:g}/{run_state.maximum_score}",
    )
    col2.metric("Average", f"{run_state.average_score:.1f}/{MAX_ROUND_SCORE}")
    col3.metric(
        "Perfect Rounds",
        f"{run_state.perfect_round_count}/{run_state.round_count}",
    )
    col4.metric("Total Time", format_duration(run_state.total_elapsed_time))
    build_share_section(run_state)

    with st.container(border=True):
        st.markdown("#### 📋 Rounds")
        _build_round_table(run_state)
    with st.container(border=True):
        st.markdown("#### 🎯 Your tendencies per quality")
        _build_quality_tendencies(run_state)
    with st.container(border=True):
        st.markdown("#### 🔎 Round details")
        _build_round_details(run_state)
    if st.button("Play again with the same settings", type="primary", width="stretch"):
        start_new_run(run_state.mode, run_state.difficulty, run_state.pool)
