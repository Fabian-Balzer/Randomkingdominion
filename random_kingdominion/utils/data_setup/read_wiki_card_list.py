"""Read the card table from a saved copy of the wiki's List of cards page.

The wiki sits behind a bot check, so the page is saved by hand in a browser
(https://wiki.dominionstrategy.com/index.php/List_of_cards, "Save page as").
"""

import re
from pathlib import Path

import pandas as pd
from bs4 import BeautifulSoup, NavigableString, Tag

from ...logger import LOGGER

# Sets the wiki names differently from this project's expansion names.
WIKI_SET_NAMES = {"Dominion": "Base"}
# Cards the wiki lists under another (e.g. a former) name.
WIKI_CARD_NAMES = {"Harem": "Farm"}


def _replace_icons(cell: Tag, debt_sep: str = "") -> None:
    """Replace the coin, debt, potion and VP icons by their alt texts (e.g. ``$4``,
    ``8D``, ``P``) and drop the hidden duplicate the wiki puts after each icon."""
    for hidden in cell.find_all("span", style=re.compile(r"font-size:\s*0")):
        hidden.decompose()
    for icon in cell.find_all("span", class_=re.compile(r"-icon$")):
        img = icon.find("img")
        if img is None:
            continue
        sep = debt_sep if "debt-icon" in icon.get("class", []) else ""
        icon.replace_with(sep + str(img.get("alt", "")))


def _cell_text(cell: Tag, debt_sep: str = "") -> str:
    """Return the plain text of a table cell, with icons as their alt texts and
    line breaks, paragraphs and dividers as single spaces."""
    _replace_icons(cell, debt_sep)
    for tag in cell.find_all(["br", "hr"]):
        tag.replace_with(" ")
    for par in cell.find_all("p"):
        par.insert_before(NavigableString(" "))
        par.insert_after(NavigableString(" "))
    text = cell.get_text("").replace("\xa0", " ")
    text = re.sub(r"\s+", " ", text).strip()
    return re.sub(r"\s+([.,;:)])", r"\1", text)


def _cell_expansion(cell: Tag) -> str:
    """Return the expansion of a Set cell, e.g. ``Base, 2E`` for the wiki's
    ``Dominion, 2E``."""
    link = cell.find("a")
    name = (link if link is not None else cell).get_text(" ", strip=True)
    name = WIKI_SET_NAMES.get(name, name)
    edition = cell.find("abbr")
    if edition is not None:
        name += f", {edition.get_text(strip=True)}"
    return name


def _cell_name(cell: Tag) -> str:
    """Return the card name, i.e. the link text without the popup picture."""
    link = cell.find("a")
    name = (link if link is not None else cell).get_text(" ", strip=True)
    return WIKI_CARD_NAMES.get(name, name)


def read_wiki_card_list(html_path: str | Path) -> pd.DataFrame:
    """Read the card table from a saved List of cards page.

    Parameters
    ----------
    html_path : str | Path
        The saved page.

    Returns
    -------
    pd.DataFrame
        One row per card with the columns ``Name``, ``Expansion``, ``Types``,
        ``Cost`` and ``Text``, formatted like ``raw_card_data.csv`` (e.g.
        ``Action - Attack``, ``$4P``, ``$8 8D``).
    """
    html = Path(html_path).read_text(encoding="utf-8")
    soup = BeautifulSoup(html, "html.parser")
    card_table = soup.find("table", class_="wikitable")
    if not isinstance(card_table, Tag):
        raise ValueError(
            f"Could not find the card table in '{html_path}'. Is it a saved copy "
            "of the List of cards page (and not e.g. the wiki's bot check page)?"
        )
    rows = card_table.find_all("tr")
    header = [th.get_text(" ", strip=True) for th in rows[0].find_all(["th", "td"])]
    col = {
        name: header.index(name) for name in ("Name", "Set", "Types", "Cost", "Text")
    }
    records = []
    for row in rows[1:]:
        cells = row.find_all(["td", "th"])
        if len(cells) < len(header):
            continue
        records.append(
            {
                "Name": _cell_name(cells[col["Name"]]),
                "Expansion": _cell_expansion(cells[col["Set"]]),
                "Types": re.sub(
                    r"\s*-\s*", " - ", cells[col["Types"]].get_text(" ", strip=True)
                ),
                "Cost": _cell_text(cells[col["Cost"]], debt_sep=" "),
                "Text": _cell_text(cells[col["Text"]]),
            }
        )
    LOGGER.info(f"Read {len(records)} cards from '{html_path}'.")
    return pd.DataFrame(records)


def find_new_wiki_cards(raw_df: pd.DataFrame, wiki_df: pd.DataFrame) -> pd.DataFrame:
    """Return the wiki cards whose names aren't in the raw card data yet.

    Only new cards are taken over: the wiki names some sets differently (e.g. the
    first-edition Cornucopia and Guilds cards) and has no columns for the
    hand-filled amounts (``Cards``, ``Buys``, ...), so rewriting the existing rows
    would lose information.

    Parameters
    ----------
    raw_df : pd.DataFrame
        The current raw card data.
    wiki_df : pd.DataFrame
        The cards read by `read_wiki_card_list`.

    Returns
    -------
    pd.DataFrame
        The new cards with the raw data's columns (amounts empty, no
        ``ImagePath``).
    """
    new = wiki_df[~wiki_df["Name"].isin(raw_df["Name"])].reset_index(drop=True)
    return new.reindex(columns=raw_df.columns.drop("ImagePath", errors="ignore"))
