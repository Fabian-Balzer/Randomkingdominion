# -*- coding: utf-8 -*-

"""Script to cut off the black borders of the DomBot images."""

# %%

from datetime import datetime
from pathlib import Path

from PIL import Image

import random_kingdominion as rk


def get_file_creation_time(fpath: Path) -> datetime:
    # Get the file creation time
    creation_time = Path(fpath).stat().st_ctime

    # Convert the creation time to a readable format
    return datetime.fromtimestamp(creation_time)


# Calculate the new size maintaining the aspect ratio
def resize_to_aspect_ratio(im: Image.Image, aspect_ratio):
    """Resize the image to the given aspect ratio, keeping its height."""
    width, height = im.size
    target_width, target_height = aspect_ratio
    new_height = int((target_height / target_width) * width)
    return im.resize((width, new_height))


def crop_landscape(cso_key: str):
    return rk.crop_img_symmetrically(rk.load_cso_img_by_key(cso_key), 0.038, 0.06)


def crop_card(cso_key: str):
    return rk.crop_img_symmetrically(rk.load_cso_img_by_key(cso_key), 0.06, 0.038)


def crop_recent_images(last_date: datetime):
    for cso_key, cso in rk.ALL_CSOS.iterrows():
        fpath = rk.PATH_CARD_PICS.joinpath(cso["ImagePath"])
        # The path where the old image will be moved to
        replace_path = fpath.with_suffix(".old.jpg")
        if get_file_creation_time(fpath) > last_date and not replace_path.exists():
            if cso["IsExtendedLandscape"]:
                cropped_img = crop_landscape(str(cso_key))
            else:
                cropped_img = crop_card(str(cso_key))
            # Move old image:
            fpath.rename(replace_path)
            cropped_img.save(fpath)


def shrink_images(folder: Path, card_height: int = 600, landscape_width: int = 800):
    """Shrink the pictures in ``folder`` to the size of the other card pictures
    (cards 375x600, landscapes 800x500; the wiki's full-size ones are 800x1280 and
    1920x1200, about three times as large as files). The originals are kept as
    ``*.old.jpg`` (gitignored); pictures that already have one, or that are small
    enough, are skipped.
    """
    for fpath in sorted(folder.glob("*.jpg")):
        old_path = fpath.with_suffix(".old.jpg")
        if fpath.name.endswith(".old.jpg") or old_path.exists():
            continue
        img = Image.open(fpath)
        width, height = img.size
        if height > width:
            scale = card_height / height
        else:
            scale = landscape_width / width
        if scale >= 1:
            continue
        new_size = (round(width * scale), round(height * scale))
        small = img.convert("RGB").resize(new_size, Image.Resampling.LANCZOS)
        img.close()
        fpath.rename(old_path)
        small.save(fpath, quality=85)
        rk.LOGGER.info(f"Shrunk '{fpath.name}' from {width}x{height} to {new_size}.")


if __name__ == "__main__":
    # crop_recent_images(datetime(2024, 8, 11))
    # shrink_images(rk.PATH_CARD_PICS / "Arcana")

    pass
# %%
