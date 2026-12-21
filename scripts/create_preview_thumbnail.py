"""Create a YouTube thumbnail for an expansion preview video.

Each video has a YAML config (see ``scripts/data/previews/``) naming the title,
the picture folder with the box art and the preview screenshots, and the pixel
boxes of the illustrations to show. Only these illustrations are cut out of the
screenshots, so no card text appears on the thumbnail.

Usage
-----
python scripts/create_preview_thumbnail.py scripts/data/previews/arcana_day1.yml
"""

import argparse
from dataclasses import dataclass
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import yaml
from matplotlib.axes import Axes
from matplotlib.patches import FancyBboxPatch
from matplotlib.text import Text
from PIL import Image

import random_kingdominion as rk
from random_kingdominion.utils.plotting import plot_gradient_image
from random_kingdominion.utils.plotting.util import (  # annotate_dominion_logo,
    set_up_fig_and_ax_for_img,
)

FIG_W, FIG_H = 12.8, 7.2
# Width over height of the axes, which keep plt.subplots' default margins
_RC = matplotlib.rcParams
AXES_ASPECT = (FIG_W * (_RC["figure.subplot.right"] - _RC["figure.subplot.left"])) / (
    FIG_H * (_RC["figure.subplot.top"] - _RC["figure.subplot.bottom"])
)
MIN_GAP = 0.02  # Between the pictures of a row, in axes units
BOX_PAD = 0.3  # Padding of the title boxes, as a fraction of the font size
TITLE_TOP = 1.0  # Upper edge of the title box, in axes units
TITLE_MAX_RIGHT = 0.985  # Longer titles are set smaller to end before this
MAX_TITLE_FONTSIZE = 28
SUBTITLE_FONTSIZE = 15
SUBTITLE_OVERLAP = 0.012  # How far the subtitle box reaches under the title box
TAG_COLORS = {"card": rk.DOM_BEIGE, "project": "#F2B8C0"}


@dataclass(frozen=True)
class ArtCrop:
    """The illustration of a card: the screenshot it's in and its pixel box
    (left, upper, right, lower)."""

    file: str
    box: tuple[int, int, int, int]
    kind: str = "card"


@dataclass(frozen=True)
class PreviewConfig:
    picture_dir: Path
    output: Path
    title: str
    subtitle: str
    box_art: str
    rows: list[list[str]]
    art_crops: dict[str, ArtCrop]
    color: str = "#9FD3E0"
    title_fontsize: float | None = None  # None: as large as fits, at most 28
    banner: str = "New Expansion!"

    @classmethod
    def from_yaml(cls, fpath: Path) -> "PreviewConfig":
        data = yaml.safe_load(fpath.read_text(encoding="utf-8"))
        picture_dir = rk.PATH_ASSETS.joinpath(data.pop("picture_dir"))
        crops = {
            name: ArtCrop(c["file"], tuple(c["box"]), c.get("kind", "card"))
            for name, c in data.pop("art_crops").items()
        }
        config = cls(
            picture_dir=picture_dir,
            output=picture_dir.joinpath(data.pop("output")),
            art_crops=crops,
            **data,
        )
        config.validate()
        return config

    def validate(self):
        for crop in self.art_crops.values():
            assert crop.kind in TAG_COLORS, f"Unknown kind '{crop.kind}'"
        missing = {n for row in self.rows for n in row} - set(self.art_crops)
        assert not missing, f"No art_crops entry for {sorted(missing)}"

    def load_art(self, name: str) -> np.ndarray:
        crop = self.art_crops[name]
        img = Image.open(self.picture_dir / crop.file).convert("RGB")
        return np.asarray(img.crop(crop.box))


def _width(img: np.ndarray, height: float) -> float:
    """Width in axes units of ``img`` shown at ``height``, keeping its aspect."""
    return height * img.shape[1] / img.shape[0] / AXES_ASPECT


def add_image(
    ax: Axes, img: np.ndarray, x0: float, y0: float, height: float, frame_lw=3.0
):
    """Draw ``img`` in a white frame with its lower left corner at (x0, y0)."""
    width = _width(img, height)
    ax.imshow(img, extent=(x0, x0 + width, y0, y0 + height), aspect="auto", zorder=2)
    pad = 0.006
    frame = FancyBboxPatch(
        (x0 - pad, y0 - pad * AXES_ASPECT),
        width + 2 * pad,
        height + 2 * pad * AXES_ASPECT,
        boxstyle="square,pad=0",
        facecolor="white",
        edgecolor="black",
        lw=frame_lw / 2,
        zorder=1,
    )
    ax.add_patch(frame)


def add_name_tag(ax: Axes, name: str, x: float, y: float, color: str):
    ax.text(
        x,
        y,
        name,
        ha="center",
        va="center",
        fontsize=12,
        fontdict={"fontproperties": rk.XKCD_FONT, "color": "black"},
        bbox={"boxstyle": "round,pad=0.3", "facecolor": color, "linewidth": 2},
        zorder=3,
    )


def add_art_row(
    ax: Axes,
    config: PreviewConfig,
    names: list[str],
    imgs: list[np.ndarray],
    x_left: float,
    x_right: float,
    y0: float,
    height: float,
):
    """Spread the illustrations evenly between x_left and x_right."""
    widths = [_width(img, height) for img in imgs]
    gap = (x_right - x_left - sum(widths)) / max(len(imgs) - 1, 1)
    x = x_left
    for name, img, w in zip(names, imgs, widths):
        add_image(ax, img, x, y0, height)
        color = TAG_COLORS[config.art_crops[name].kind]
        add_name_tag(ax, name, x + w / 2, y0 + 0.005, color)
        x += w + gap


def add_art_panel(ax: Axes, config: PreviewConfig, x_right: float, top: float):
    """Beige panel with one row of illustrations per entry of ``config.rows``,
    each row as large as fits the panel's width, spread evenly over its height."""
    panel = FancyBboxPatch(
        (0.0, 0.0),
        x_right,
        top,
        boxstyle="round,pad=0.0,rounding_size=0.015",
        edgecolor="black",
        lw=2,
        facecolor=rk.DOM_BEIGE,
        zorder=0,
    )
    ax.add_patch(panel)
    margin = 0.02
    row_width = x_right - 2 * margin
    rows = [(names, [config.load_art(n) for n in names]) for names in config.rows]
    heights = [
        min(
            0.4,
            (row_width - MIN_GAP * (len(imgs) - 1)) / sum(_width(i, 1) for i in imgs),
        )
        for _, imgs in rows
    ]
    v_gap = (top - sum(heights)) / (len(rows) + 1)
    y = top
    for (names, imgs), h in zip(rows, heights):
        y -= v_gap + h
        add_art_row(ax, config, names, imgs, margin, x_right - margin, y, h)


def _pad_in_axes(ax: Axes, fontsize: float, horizontal: bool = False) -> float:
    """Padding around a text box (BOX_PAD times the font size) in axes units."""
    ax_size = ax.bbox.width if horizontal else ax.bbox.height
    return BOX_PAD * fontsize / 72 * ax.figure.dpi / ax_size


def _shrink_to_fit(ax: Axes, text: Text, max_right: float, min_fontsize: float = 8):
    """Lower the font size of ``text`` until its box ends left of ``max_right``."""
    renderer = ax.figure.canvas.get_renderer()
    while (fontsize := text.get_fontsize()) > min_fontsize:
        extent = text.get_window_extent(renderer)
        right = (extent.x1 - ax.bbox.x0) / ax.bbox.width
        if right + _pad_in_axes(ax, fontsize, horizontal=True) <= max_right:
            break
        text.set_fontsize(fontsize - 0.5)


def add_titles(ax: Axes, config: PreviewConfig):
    """Title and subtitle, as in the other thumbnails. The title box hangs from
    the top edge, and the subtitle box sits right below it whatever the title's
    font size. Both are clipped by the black border."""
    fontdict = {"fontproperties": rk.XKCD_FONT, "color": "k"}
    bbox = {"boxstyle": f"round,pad={BOX_PAD}", "facecolor": config.color}
    title = ax.text(
        0.0,
        0.0,  # Set below, once the font size is known
        " " + config.title,
        va="top",
        fontsize=config.title_fontsize or MAX_TITLE_FONTSIZE,
        bbox=bbox,
        fontdict=fontdict,
        zorder=5,
        clip_on=True,
    )
    if config.title_fontsize is None:
        _shrink_to_fit(ax, title, TITLE_MAX_RIGHT)
    fontsize = title.get_fontsize()
    text_top = TITLE_TOP - _pad_in_axes(ax, fontsize)
    title.set_y(text_top)
    # The title's height is only known once it's laid out
    extent = title.get_window_extent(ax.figure.canvas.get_renderer())
    text_height = extent.height / ax.bbox.height
    title_bottom = text_top - text_height - _pad_in_axes(ax, fontsize)
    ax.text(
        0.015,
        title_bottom + SUBTITLE_OVERLAP - _pad_in_axes(ax, SUBTITLE_FONTSIZE),
        config.subtitle,
        va="top",
        fontsize=SUBTITLE_FONTSIZE,
        bbox=bbox,
        fontdict=fontdict,
        zorder=4,
        clip_on=True,
    )


def create_preview_thumbnail(config: PreviewConfig) -> Path:
    fig, ax = set_up_fig_and_ax_for_img((FIG_W, FIG_H))
    plot_gradient_image(ax, extent=(0, 1, 0, 1), direction="horizontal", cmap="gray_r")
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)

    add_titles(ax, config)
    # annotate_dominion_logo(ax, 0.995, 0.845, 0.36)

    # Box art on the right, with the banner on its upper edge
    box_art = np.asarray(Image.open(config.picture_dir / config.box_art).convert("RGB"))
    box_h = 0.74
    box_w = _width(box_art, box_h)
    box_x = 1 - box_w - 0.008
    add_image(ax, box_art, box_x, 0.015, box_h, frame_lw=4)
    ax.text(
        box_x + box_w / 2,
        box_h + 0.02,
        config.banner,
        ha="center",
        va="center",
        fontsize=24,
        color="white",
        bbox={"boxstyle": "round,pad=0.4", "facecolor": rk.DOM_BLUE, "linewidth": 2},
        zorder=5,
    )

    add_art_panel(ax, config, box_x - 0.017, 0.76)

    fig.savefig(config.output, pad_inches=0.2, bbox_inches="tight", dpi=200)
    plt.close(fig)
    return config.output


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("config", type=Path, help="YAML config of the video")
    args = parser.parse_args()
    fpath = create_preview_thumbnail(PreviewConfig.from_yaml(args.config))
    rk.LOGGER.info(f"Saved the thumbnail to {fpath}")


if __name__ == "__main__":
    main()
