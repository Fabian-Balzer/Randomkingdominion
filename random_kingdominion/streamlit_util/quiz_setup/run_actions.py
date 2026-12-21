"""Starting quiz runs, from the start screen and from within a run."""

import streamlit as st

from .kingdom_pool import QuizKingdomPool, draw_quiz_kingdom
from .persistence import persist_quiz_run, restore_persisted_quiz_run
from .run_state import QuizDifficulty, QuizMode, QuizRunState
from .scoring import QUIZ_QUALITY_NAMES
from .util import reset_quiz_answers


def _begin_run(
    mode: QuizMode,
    difficulty: QuizDifficulty,
    pool: QuizKingdomPool,
    exclude: set[str] | None = None,
) -> None:
    run_state = QuizRunState.start(
        mode.round_count,
        difficulty=difficulty,
        kingdom=draw_quiz_kingdom(pool, exclude=exclude or set()),
        mode=mode,
        pool=pool,
    )
    persist_quiz_run(st.session_state, run_state)
    reset_quiz_answers(st.session_state, QUIZ_QUALITY_NAMES)


def start_new_run(
    mode: QuizMode, difficulty: QuizDifficulty, pool: QuizKingdomPool
) -> None:
    _begin_run(mode, difficulty, pool)
    st.rerun(scope="app")


def reroll_practice_kingdom() -> None:
    # Reads the run itself instead of taking it as an argument, as callback
    # arguments end up in session state, which has to stay picklable
    run_state = restore_persisted_quiz_run(st.session_state)
    if run_state is None:
        return
    try:
        _begin_run(
            QuizMode.PRACTICE,
            run_state.difficulty,
            run_state.pool,
            exclude=run_state.used_kingdoms,
        )
    except ValueError:
        # The current kingdom was the only one left in the pool
        _begin_run(QuizMode.PRACTICE, run_state.difficulty, run_state.pool)
