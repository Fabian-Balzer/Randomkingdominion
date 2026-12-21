"""No widget gets its value both through a default (`value=`, `default=`) and through
`st.session_state` (M6): Streamlit then ignores the default and warns once per server
process. The warnings only show up once a button or another widget writes the state, so
the pages are used here, not just loaded."""

from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from streamlit import config
from streamlit.elements.lib import policies
from streamlit.testing.v1 import AppTest

pytestmark = pytest.mark.slow

REPO_ROOT = Path(__file__).resolve().parents[1]
KINGDOM = "Village, Smithy, Chapel, Market, Witch, Moat, Cellar, Workshop, Gardens"


class _WarningRecorder:
    """Stands in for Streamlit's logger and keeps the keys it warns about."""

    def __init__(self) -> None:
        self.keys: set[str] = set()

    def warning(self, _message: str, key: str, **_kwargs) -> None:
        self.keys.add(key)


@pytest.fixture
def duplicated_keys(monkeypatch: pytest.MonkeyPatch) -> Iterator[set[str]]:
    monkeypatch.chdir(REPO_ROOT)
    recorder = _WarningRecorder()
    monkeypatch.setattr(policies, "_LOGGER", recorder)
    get_session_state = policies.get_session_state

    def _get_session_state_and_rearm():
        # Streamlit only warns about the first widget; this runs before each check
        policies._shown_default_value_warning = False
        return get_session_state()

    monkeypatch.setattr(policies, "get_session_state", _get_session_state_and_rearm)
    options = {
        "global.disableWidgetStateDuplicationWarning": False,
        # Some widgets still use lambdas as callbacks (see conftest.py)
        "runner.enforceSerializableSessionState": False,
    }
    previous = {option: config.get_option(option) for option in options}
    for option, value in options.items():
        config.set_option(option, value)
    yield recorder.keys
    for option, value in previous.items():
        config.set_option(option, value)


def _click(at: AppTest, label: str) -> None:
    next(b for b in at.button if b.label.strip() == label).click().run()


def _segmented(at: AppTest, key: str):
    return next(s for s in at.get("button_group") if s.key == key)


def _use_randomizer(at: AppTest) -> None:
    for label in ["Select all", "Clear selection", "Select all except 1E"]:
        _click(at, label)
    assert "Base, 1E" not in at.session_state["selected_expansions"]

    _click(at, "Exclude all")
    assert at.checkbox(key="forbid_draw").value is True
    _click(at, "Enable all")
    assert at.checkbox(key="forbid_draw").value is False
    assert at.slider(key="requested_draw").value == 2
    _click(at, "Reset")
    assert at.slider(key="requested_draw").value == 0

    _click(at, "Deselect All")
    assert _segmented(at, "allowed_card_levels").value == []
    _click(at, "Select All")
    assert _segmented(at, "allowed_card_levels").value == list(range(11))

    # What the oracle's "To Randomizer" button does
    at.session_state["partial_kingdom_input"] = KINGDOM
    at.run()
    assert at.text_input(key="partial_kingdom_input").value == KINGDOM
    _click(at, "Randomize a new Kingdom with the options selected below!")
    assert at.session_state["randomized_kingdom"] != ""
    _click(at, "Clear")
    assert at.text_input(key="partial_kingdom_input").value == ""


def _use_oracle(at: AppTest) -> None:
    _segmented(at, "kingdom_select_group").set_value("Recommended").run()
    at.multiselect(key="kingdom_select_exp_filters").set_value(["Base, 2E"]).run()
    at.multiselect(key="kingdom_select_cso_filters").set_value(["Village"]).run()
    assert at.multiselect(key="kingdom_select_exp_filters").value == ["Base, 2E"]

    _click(at, "Random\nSelection")
    assert "Village" in at.text_input(key="oracle_kingdom_input").value
    select = at.selectbox(key="kingdom_select_existing")
    select.set_value(select.options[1]).run()
    assert "Village" in at.text_input(key="oracle_kingdom_input").value
    _click(at, "Clear")
    assert at.text_input(key="oracle_kingdom_input").value == ""


def _use_pair_filters(at: AppTest, pair_type: str) -> None:
    at.checkbox(key=f"{pair_type}_exclude_first_edition").uncheck().run()
    at.checkbox(key=f"{pair_type}_require_all_csos").uncheck().run()
    at.text_input(key=f"{pair_type}_cso_filtering_input").input("Village").run()
    at.multiselect(key=f"{pair_type}_expansion_filter").set_value(["Base, 2E"]).run()
    assert at.checkbox(key=f"{pair_type}_exclude_first_edition").value is False

    _click(at, "Reset Filters")
    assert at.checkbox(key=f"{pair_type}_exclude_first_edition").value is True
    assert at.checkbox(key=f"{pair_type}_require_all_csos").value is True
    assert at.text_input(key=f"{pair_type}_cso_filtering_input").value == ""
    assert at.multiselect(key=f"{pair_type}_expansion_filter").value == []


def _use_combos(at: AppTest) -> None:
    _use_pair_filters(at, "combo")
    assert not any("Weak" in t for t in _segmented(at, "combos_types_filter").value)


def _use_interactions(at: AppTest) -> None:
    _use_pair_filters(at, "inter")


def _use_database(at: AppTest) -> None:
    _click(at, "Deselect All")
    assert _segmented(at, "allowed_card_level_filtering").value == []
    _click(at, "Select All")
    assert _segmented(at, "allowed_card_level_filtering").value == list(range(11))
    at.checkbox(key="expansions_disable_1e").check().run()
    assert at.checkbox(key="expansions_disable_1e").value is True


def _use_quiz(at: AppTest) -> None:
    _click(at, "Select all")
    _segmented(at, "_quiz_difficulty_selection").set_value("easy").run()
    _click(at, "Start Practice")
    _segmented(at, "_quiz_quality_buy_str").set_value("yes").run()
    _click(at, "Stop / Reset")
    _click(at, "Stop quiz")
    assert _segmented(at, "_quiz_difficulty_selection").value == "easy"


@pytest.mark.parametrize(
    ("page", "use_page"),
    [
        ("randomizer", _use_randomizer),
        ("kingdom_oracle", _use_oracle),
        ("combos", _use_combos),
        ("interactions", _use_interactions),
        ("database_display", _use_database),
        ("quiz", _use_quiz),
    ],
)
def test_no_widget_gets_a_default_and_a_state_value(
    page: str, use_page: Callable[[AppTest], None], duplicated_keys: set[str]
) -> None:
    path = REPO_ROOT / "streamlit_pages" / f"{page}.py"
    at = AppTest.from_file(str(path), default_timeout=120).run()
    use_page(at)

    assert [e.message for e in at.exception] == []
    assert sorted(duplicated_keys) == []
