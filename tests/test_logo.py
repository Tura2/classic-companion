"""The logo is shown from logo.ico's frames drawn for each size, not the 256 px one shrunk (blurry)."""
import io

from PIL import Image

import logo


def test_every_size_the_page_asks_for_has_its_own_frame():
    # the header (32 px at 100-200 %), the setup leaf (24 px) and the window (48 px at 100-150 %)
    for n in (32, 40, 48, 64, 24, 30, 36, 60, 72):
        raw = logo.png(n)
        assert raw, n
        assert Image.open(io.BytesIO(raw)).size == (n, n)


def test_a_size_without_a_frame_is_none_not_a_stretched_one():
    assert logo.png(33) is None
    assert logo.png(9999) is None


def test_nearest_picks_the_closest_frame():
    assert logo.nearest(57).size == (56, 56)
    assert logo.nearest(58).size == (60, 60)     # a tie: the bigger one
    assert logo.nearest(61).size == (60, 60)
