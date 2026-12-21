"""Links that open a kingdom in the Oracle: building them, and opening them (slow)."""

import doctest
from collections.abc import Iterator
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest
import yaml
from streamlit import config
from streamlit.testing.v1 import AppTest

from random_kingdominion.constants import KINGDOM_FILES
from random_kingdominion.kingdom import Kingdom
from random_kingdominion.utils import kingdom_links
from random_kingdominion.utils.kingdom_links import get_kingdom_link

REPO_ROOT = Path(__file__).resolve().parents[1]
ORACLE_PAGE = REPO_ROOT / "streamlit_pages" / "kingdom_oracle.py"
INPUT_KEY = "oracle_kingdom_input"
DAILY = "2025-01-01"


def test_docstring_examples():
    result = doctest.testmod(kingdom_links)
    assert result.attempted > 0 and result.failed == 0


def test_links_carry_the_whole_kingdom():
    text = KINGDOM_FILES.recommended.read_text(encoding="utf-8")
    for stored in yaml.load(text, Loader=yaml.CSafeLoader)[::5]:
        kingdom_str = Kingdom.from_dict(stored).get_dombot_csv_string()
        link = get_kingdom_link(kingdom_str)
        assert not set(" ()'") & set(link), link
        assert parse_qs(urlsplit(link).query) == {"kingdom": [kingdom_str]}


@pytest.fixture
def app(monkeypatch: pytest.MonkeyPatch) -> Iterator[AppTest]:
    monkeypatch.chdir(REPO_ROOT)
    # Some widgets still use lambdas as callbacks (see conftest.py)
    option = "runner.enforceSerializableSessionState"
    previous = config.get_option(option)
    config.set_option(option, False)
    yield AppTest.from_file(str(ORACLE_PAGE), default_timeout=120)
    config.set_option(option, previous)


def _params(at: AppTest) -> dict[str, str]:
    return dict(at.query_params)


def _shows(at: AppTest, text: str) -> bool:
    return any(text in code.value for code in at.code)


@pytest.mark.slow
def test_link_opens_a_kingdom_and_the_url_follows_the_input(app: AppTest) -> None:
    kingdom_str = "Young Witch (Moat), Village, Smithy, Way of the Mouse (Harbinger)"
    app.query_params["kingdom"] = kingdom_str
    app.run()
    assert [e.message for e in app.exception] == []
    assert app.text_input(key=INPUT_KEY).value == kingdom_str
    assert _shows(app, "Young Witch (Moat)")
    assert _shows(app, "/oracle?kingdom=")

    app.text_input(key=INPUT_KEY).input("Witch, Moat").run()
    assert _params(app) == {"kingdom": "Witch, Moat"}
    next(b for b in app.button if b.label.strip() == "Clear").click().run()
    assert app.text_input(key=INPUT_KEY).value == ""
    assert _params(app) == {}


@pytest.mark.slow
def test_daily_link_keeps_the_name_until_the_kingdom_changes(app: AppTest) -> None:
    app.query_params["daily"] = DAILY
    app.run()
    assert [e.message for e in app.exception] == []
    assert app.session_state["kingdom_name"] == f"{DAILY} [TGG Dailies]"
    assert _params(app) == {"daily": DAILY}
    assert _shows(app, f"/oracle?daily={DAILY}")

    app.text_input(key=INPUT_KEY).input("Witch, Moat").run()
    assert _params(app) == {"kingdom": "Witch, Moat"}
    assert not _shows(app, "daily=")


@pytest.mark.slow
def test_back_button_returns_to_the_previous_kingdom(app: AppTest) -> None:
    """The page used to write the current kingdom's URL again, so "back" got stuck."""
    app.run()
    for kingdom_str in ["Village", "Witch, Moat"]:
        app.text_input(key=INPUT_KEY).input(kingdom_str).run()

    # What the browser sends after going back: another URL, but the same input
    app.query_params["kingdom"] = "Village"
    app.run()
    assert app.text_input(key=INPUT_KEY).value == "Village"
    assert _params(app) == {"kingdom": "Village"}

    app.query_params.clear()
    app.run()
    assert app.text_input(key=INPUT_KEY).value == ""
    assert _params(app) == {}

    # An edit wins over a URL that the browser hasn't updated yet
    app.query_params["kingdom"] = "Village"
    app.text_input(key=INPUT_KEY).input("Smithy").run()
    assert app.text_input(key=INPUT_KEY).value == "Smithy"
    assert _params(app) == {"kingdom": "Smithy"}


@pytest.mark.slow
def test_selected_daily_gets_the_short_url(app: AppTest) -> None:
    app.run()
    assert _params(app) == {}
    groups = next(s for s in app.get("button_group") if s.key == "kingdom_select_group")
    groups.set_value("TGG Dailies").run()
    select = app.selectbox(key="kingdom_select_existing")
    select.set_value(next(o for o in select.options if o.startswith(DAILY))).run()
    assert _params(app) == {"daily": DAILY}


@pytest.mark.slow
@pytest.mark.parametrize(
    ("param", "value"),
    [
        ("kingdom", "Nonsense Card, Young Witch (Moat"),
        ("kingdom", ")((,,"),
        ("kingdom", "<b>bold</b>"),
        ("kingdom", "  "),
        ("daily", "1999-01-01"),
        ("daily", "`<b>x</b>`"),
        ("daily", ""),
    ],
)
def test_bad_links_never_raise(app: AppTest, param: str, value: str) -> None:
    app.query_params[param] = value
    app.run()
    assert [e.message for e in app.exception] == []
    if param == "daily" and value:
        assert any("There's no Daily for" in w.value for w in app.warning)
        app.text_input(key=INPUT_KEY).input("Witch, Moat").run()
        assert not any("There's no Daily for" in w.value for w in app.warning)
        assert _params(app) == {"kingdom": "Witch, Moat"}
