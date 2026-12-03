"""Companion's logo at the size it's shown, from logo.ico's frames (tools/make_icon.py).

The logo is pixel art drawn at 256 px. Shrunk by the browser or Tk to 30-60 px it comes out
smudged (the browser) or with rows of pixels dropped (Tk). logo.ico holds a frame drawn for each
size Windows uses, so a page or window asks for the one that matches its pixels instead.
"""
import io
import threading

from paths import RES_DIR

ICO = RES_DIR / "web" / "logo.ico"
_frames, _lock = {}, threading.Lock()


def sizes():
    """The sizes logo.ico has a frame for."""
    from PIL import Image
    with Image.open(ICO) as im:
        return sorted(s[0] for s in im.info.get("sizes", ()))


def frame(n):
    """logo.ico's n px frame as a PIL image, or None when it has no frame of that size."""
    from PIL import Image
    with _lock:
        if n not in _frames:
            try:
                with Image.open(ICO) as im:
                    if (n, n) not in im.info.get("sizes", ()):
                        return None
                    im.size = (n, n)
                    _frames[n] = im.convert("RGBA")
            except OSError:
                return None
        return _frames[n]


def nearest(n):
    """The frame closest to n px (never a stretched one: the page or window shows it as it is)."""
    have = sizes()
    return frame(min(have, key=lambda s: (abs(s - n), -s))) if have else None


def png(n):
    """The n px frame as PNG bytes, or None."""
    im = frame(n)
    if im is None:
        return None
    out = io.BytesIO()
    im.save(out, "PNG")
    return out.getvalue()
