"""Links that open a kingdom in the app's Kingdom Oracle."""

import re
from urllib.parse import quote

from ..constants import APP_DOMAIN

KINGDOM_URL_PARAM = "kingdom"
DAILY_URL_PARAM = "daily"

# How the Oracle names a selected Daily: its date, and where it's from
DAILY_NAME_SUFFIX = "TGG Dailies"
_DAILY_NAME = re.compile(rf"(\d{{4}}-\d{{2}}-\d{{2}}) \[{DAILY_NAME_SUFFIX}\]")


def get_oracle_url_params(kingdom_str: str, kingdom_name: str = "") -> dict[str, str]:
    """The URL parameters for a kingdom: only the date for a Daily, which is shorter
    and keeps its name and video, otherwise the kingdom string.

    Parameters
    ----------
    kingdom_str : str
        The kingdom as a DomBot string.
    kingdom_name : str, optional
        The name the Oracle displays for it.

    Examples
    --------
    >>> get_oracle_url_params("Village, Smithy")
    {'kingdom': 'Village, Smithy'}
    >>> get_oracle_url_params("Village, Smithy", "2026-12-21 [TGG Dailies]")
    {'daily': '2026-12-21'}
    """
    if match := _DAILY_NAME.fullmatch(kingdom_name):
        return {DAILY_URL_PARAM: match[1]}
    return {KINGDOM_URL_PARAM: kingdom_str} if kingdom_str else {}


def get_kingdom_link(kingdom_str: str, kingdom_name: str = "") -> str:
    """The link that opens a kingdom in the Oracle. Everything but commas is encoded,
    as e.g. Discord ends links at spaces and may drop a closing parenthesis.

    Examples
    --------
    >>> get_kingdom_link("Young Witch (Moat), Village")
    'https://randomkingdominion.streamlit.app/oracle?kingdom=Young%20Witch%20%28Moat%29,%20Village'
    """
    params = get_oracle_url_params(kingdom_str, kingdom_name)
    query = "&".join(f"{key}={quote(val, safe=',')}" for key, val in params.items())
    return f"https://{APP_DOMAIN}/oracle" + (f"?{query}" if query else "")
