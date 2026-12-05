"""The quick slots (12, in a 4 x 3 grid at the game's bottom right): each slot's count read by the
game's own digit pictures (ItemNo), its item told by its icon, and potions drunk counted from
counts going down.

The frames here are made the way the game makes them: digits and icons drawn at the game's own
1228 x 768 over a busy background, then stretched to the 1920 x 1200 window."""
import numpy as np
from PIL import Image

import native
import quickslots

NW, NH = 1228, 768


def background(seed=7):
    """A busy background, like the slots' own art and the map behind them."""
    rng = np.random.default_rng(seed)
    small = rng.integers(60, 230, (48, 77, 3)).astype(np.uint8)
    big = Image.fromarray(small).resize((NW, NH), Image.BICUBIC)
    noise = rng.integers(-18, 18, (NH, NW, 3))
    return np.clip(np.asarray(big, int) + noise, 0, 255).astype(float)


def sprite(d):
    a = np.asarray(Image.open(quickslots.DIGIT_DIR / f"{d}.png").convert("RGBA"), float)
    return a[..., :3], a[..., 3:] / 255


def paste(pic, rgba, x, y):
    rgb, al = rgba
    h, w = rgb.shape[:2]
    region = pic[y:y + h, x:x + w]
    region[:] = al * rgb + (1 - al) * region


def draw_count(pic, slot, n):
    _, x, y = quickslots.count_spots((NW, NH))[slot]
    for ch in str(n):
        paste(pic, sprite(int(ch)), x, y)
        x += quickslots.ADV[int(ch)]


def stretch(pic):
    return Image.fromarray(np.clip(np.rint(pic), 0, 255).astype(np.uint8)).resize((1920, 1200), Image.BILINEAR)


def frame(counts, bg=None, extra=None):
    """A 1920 x 1200 frame with `counts` {slot: count} drawn at their spots."""
    pic = background() if bg is None else bg.copy()
    for slot, n in counts.items():
        draw_count(pic, slot, n)
    if extra:
        extra(pic)
    return stretch(pic)


def read_all(f):
    return quickslots.Digits().read_all(f)


def test_reads_counts_at_each_spot():
    want = {0: 93, 1: 145, 3: 52, 5: 65, 7: 0, 11: 1203}
    got = read_all(frame(want))
    assert got == [want.get(s) for s in range(12)]


def test_one_is_narrow():
    got = read_all(frame({2: 111, 6: 1203, 9: 10}))
    assert (got[2], got[6], got[9]) == (111, 1203, 10)


def test_a_covered_first_digit_reads_none():
    def cover(pic):
        _, x, y = quickslots.count_spots((NW, NH))[5]
        pic[y - 1:y + 12, x - 1:x + 5] = 128           # the "1" of 145 under something flat and grey
    got = read_all(frame({5: 145}, extra=cover))
    assert got[5] in (None, 45)
    assert got[5] is None              # recorded 2026-11-15: a covered first digit reads nothing


def test_the_spots_sit_where_measured():
    spots = quickslots.count_spots((NW, NH))
    assert [s[0] for s in spots] == list(range(12))
    assert spots[4][1:] == (871, 649) and spots[5][1:] == (906, 649) and spots[7][1:] == (976, 649)
    assert spots[9][1:] == (906, 683)


def test_reading_twelve_slots_is_quick():
    import time
    f, d = frame({0: 93, 1: 145, 3: 52, 5: 65}), quickslots.Digits()
    d.read_all(f)
    t = time.perf_counter()
    for _ in range(5):
        d.read_all(f)
    assert (time.perf_counter() - t) / 5 < 0.025       # ~10 ms alone; the whole look's budget is 60 ms


# ---- naming a slot's item by its icon

def shape_icon(kind, colour, h=30, w=27):
    """A made-up icon: a filled potion-ish blob (kind "round") or a box with a stripe ("box")."""
    a = np.zeros((h, w, 4))
    yy, xx = np.mgrid[:h, :w]
    if kind == "round":
        inside = (yy - h * 0.6) ** 2 / (h * 0.4) ** 2 + (xx - w / 2) ** 2 / (w * 0.45) ** 2 <= 1
        inside |= (np.abs(xx - w / 2) < 3) & (yy < h * 0.3)
    else:
        inside = (yy > 3) & (yy < h - 2) & (xx > 2) & (xx < w - 3)
    a[inside, :3] = colour
    edge = inside & ~np.roll(inside, 1, 0) | inside & ~np.roll(inside, 1, 1)
    a[edge, :3] = (20, 20, 20)
    a[inside, 3] = 255
    a[(yy % 7 == 3) & inside, :3] = (240, 240, 240)       # a shine stripe, so it isn't flat
    return a


ICONS = {2000001: ("Orange Potion", shape_icon("round", (240, 140, 30))),
         2000000: ("Red Potion", shape_icon("round", (220, 30, 30))),
         2000003: ("Blue Potion", shape_icon("round", (30, 50, 220))),
         2010000: ("Apple", shape_icon("box", (120, 200, 60), 26, 26))}


def icon_files(tmp_path, icons=ICONS):
    for iid, (_, a) in icons.items():
        Image.fromarray(a.astype(np.uint8), "RGBA").save(tmp_path / f"{iid}.png")
    return quickslots.Icons([(iid, name) for iid, (name, _) in icons.items()],
                            lambda iid: (tmp_path / f"{iid}.png") if (tmp_path / f"{iid}.png").exists() else None)


def draw_icon(pic, slot, a):
    x, y = quickslots.icon_spot((NW, NH), slot, a.shape[:2])
    paste(pic, (a[..., :3], a[..., 3:] / 255), x, y)


def slot_frame(icons_by_slot, counts=None, extra=None):
    pic = background()
    for slot, a in icons_by_slot.items():
        draw_icon(pic, slot, a)
    for slot, n in (counts or {}).items():
        draw_count(pic, slot, n)
    if extra:
        extra(pic)
    return stretch(pic)


def names(icons, f):
    return quickslots.slot_names(icons, f)


def test_names_the_icon_in_a_slot(tmp_path):
    icons = icon_files(tmp_path)
    icons.load()
    assert icons.ready
    for iid, (name, a) in ICONS.items():
        assert names(icons, slot_frame({5: a}))[5] == name


def test_same_shape_other_colour_is_told_apart(tmp_path):
    icons = icon_files(tmp_path)
    icons.load()
    got = names(icons, slot_frame({4: ICONS[2000001][1], 5: ICONS[2000000][1], 9: ICONS[2000003][1]}))
    assert (got[4], got[5], got[9]) == ("Orange Potion", "Red Potion", "Blue Potion")


def test_a_skill_or_empty_slot_is_none(tmp_path):
    icons = icon_files(tmp_path)
    icons.load()
    skill = shape_icon("box", (200, 200, 200), 30, 30)
    skill[10:20, 5:25, :3] = (90, 60, 160)
    got = names(icons, slot_frame({3: skill}))
    assert got[3] is None and got[0] is None


def test_label_and_count_over_the_icon_still_name_it(tmp_path):
    icons = icon_files(tmp_path)
    icons.load()

    def label(pic):
        x, y = quickslots.slot_origin((NW, NH), 9)
        pic[y + 1:y + 9, x + 2:x + 22] = (235, 235, 245)           # a key's name, "Shift", over the top left
    got = names(icons, slot_frame({9: ICONS[2000001][1]}, counts={9: 145}, extra=label))
    assert got[9] == "Orange Potion"


def test_nothing_is_named_before_the_icons_load(tmp_path):
    icons = icon_files(tmp_path)
    assert not icons.ready
    assert names(icons, slot_frame({5: ICONS[2000001][1]})) == [None] * 12


def test_a_slot_looking_the_same_is_not_matched_again(tmp_path):
    icons = icon_files(tmp_path)
    icons.load()
    pic = background()
    draw_icon(pic, 5, ICONS[2000001][1])
    rng = np.random.default_rng(1)
    names(icons, stretch(pic))
    done = icons.work
    again = names(icons, stretch(pic + rng.integers(-3, 4, pic.shape)))     # a little noise, as frame to frame
    assert again[5] == "Orange Potion" and icons.work == done


def test_a_slot_cut_by_the_frames_edge_is_none_not_an_error(tmp_path):
    # the window past the screen's edge (reported 2026-12-04): a slot narrower than its place
    icons = icon_files(tmp_path)
    icons.load()
    win = np.zeros((quickslots.CH + 2, quickslots.CW + 2, 3))
    icons.name(win, 3)
    for cut in (win[:, :25], win[:21]):
        assert icons.name(cut, 3) is None


# ---- counting potions drunk

ORANGE, BLUE = ICONS[2000001][1], ICONS[2000003][1]


def tracker(tmp_path, ready=True):
    icons = icon_files(tmp_path)
    if ready:
        icons.load()
    return quickslots.QuickSlots(icons)


def run(qs, looks):
    """Feed looks, each {slot: (icon, count)} (count None: covered), 0.4 s apart: the events per look."""
    out = []
    for i, look in enumerate(looks):
        f = slot_frame({s: ic for s, (ic, _) in look.items()},
                       counts={s: n for s, (_, n) in look.items() if n is not None})
        out.append(qs.step(f, 100 + 0.4 * i))
    return out


def test_first_look_is_a_baseline(tmp_path):
    assert run(tracker(tmp_path), [{4: (BLUE, 93)}]) == [[]]


def test_a_drop_counts_once_two_looks_agree(tmp_path):
    got = run(tracker(tmp_path), [{4: (BLUE, n)} for n in (93, 90, 90, 90)])
    assert got == [[], [], [("used", "Blue Potion", 3)], []]


def test_a_one_look_blip_is_not_counted(tmp_path):
    got = run(tracker(tmp_path), [{4: (BLUE, n)} for n in (93, 80, 93, 93)])
    assert got == [[]] * 4


def test_the_last_potion_counts(tmp_path):
    got = run(tracker(tmp_path), [{9: (ORANGE, n)} for n in (1, 0, 0)])
    assert got[-1] == [("used", "Orange Potion", 1)]


def test_pickups_are_not_counted(tmp_path):
    got = run(tracker(tmp_path), [{4: (BLUE, n)} for n in (93, 94, 94, 92, 92)])
    assert sum(got, []) == [("used", "Blue Potion", 2)]


def test_a_slot_changing_item_rebaselines(tmp_path):
    looks = [{4: (BLUE, 93)}, {4: (ORANGE, 65)}, {4: (ORANGE, 65)}, {4: (ORANGE, 60)}, {4: (ORANGE, 60)}]
    assert sum(run(tracker(tmp_path), looks), []) == [("used", "Orange Potion", 5)]


def test_a_big_drop_is_not_counted(tmp_path):
    got = run(tracker(tmp_path), [{5: (ORANGE, n)} for n in (145, 45, 45, 45)])      # a "1" covered, say
    assert sum(got, []) == []


def test_a_skill_slot_is_ignored(tmp_path):
    skill = shape_icon("box", (200, 200, 200), 30, 30)
    skill[10:20, 5:25, :3] = (90, 60, 160)
    got = run(tracker(tmp_path), [{11: (skill, n)} for n in (2, 1, 1, 1)])
    assert sum(got, []) == []


def test_an_unreadable_look_rebaselines(tmp_path):
    got = run(tracker(tmp_path), [{4: (BLUE, n)} for n in (93, None, 90, 90)])
    assert sum(got, []) == []


def test_nothing_until_the_icons_are_ready(tmp_path):
    qs = tracker(tmp_path, ready=False)
    got = run(qs, [{4: (BLUE, n)} for n in (93, 90, 90)])
    assert sum(got, []) == []
    qs.icons.load()
    got = run(qs, [{4: (BLUE, n)} for n in (90, 88, 88)])
    assert sum(got, []) == [("used", "Blue Potion", 2)]


def test_two_slots_at_once(tmp_path):
    looks = [{4: (BLUE, 93), 9: (ORANGE, 65)}, {4: (BLUE, 92), 9: (ORANGE, 63)}, {4: (BLUE, 92), 9: (ORANGE, 63)}]
    assert sorted(sum(run(tracker(tmp_path), looks), [])) == [("used", "Blue Potion", 1), ("used", "Orange Potion", 2)]


def test_one_potion_on_two_keys_counts_once(tmp_path):
    """A quick slot shows the item's total in the bag, so two slots holding it fall together."""
    looks = [{4: (BLUE, n), 9: (BLUE, n)} for n in (93, 90, 90)]
    assert sum(run(tracker(tmp_path), looks), []) == [("used", "Blue Potion", 3)]


def test_a_potion_moved_to_another_slot_is_not_counted(tmp_path):
    looks = [{4: (BLUE, 93)}, {9: (BLUE, 93)}, {9: (BLUE, 93)}, {9: (BLUE, 91)}, {9: (BLUE, 91)}]
    assert sum(run(tracker(tmp_path), looks), []) == [("used", "Blue Potion", 2)]


def test_a_covered_last_digit_is_not_counted(tmp_path):
    def cover_last(pic):
        _, x, y = quickslots.count_spots((NW, NH))[4]
        pic[y - 1:y + 12, x + 8:x + 17] = 128            # the "5" of 15 under something flat and grey
    qs = tracker(tmp_path)
    out = [qs.step(slot_frame({4: BLUE}, counts={4: 15}), 100)]
    for i in range(3):
        out.append(qs.step(slot_frame({4: BLUE}, counts={4: 15}, extra=cover_last), 100.4 + 0.4 * i))
    out.append(qs.step(slot_frame({4: BLUE}, counts={4: 15}), 102))
    assert sum(out, []) == []


def cursor():
    """The mouse pointer, roughly: a white arrow with a dark outline, 12 x 19."""
    arrow = np.zeros((19, 12), bool)
    for r in range(19):
        arrow[r, :min(r + 1, 12) if r < 13 else max(0, 6 - (r - 13))] = True
    inner = np.zeros_like(arrow)
    inner[1:-1, 1:-1] = arrow[2:, 2:] & arrow[:-2, :-2] & arrow[1:-1, 2:] & arrow[1:-1, :-2]
    return arrow, inner


def test_the_cursor_over_a_count_never_reads_as_a_few_drunk():
    """Measured 2026-11-15 over 10..99 at 225 places: reads come back right, none, cut short (guarded
    by the tracker) or 8x as 3x (a drop over MAX_DROP): never a smaller count within MAX_DROP."""
    d, bg, (arrow, inner) = quickslots.Digits(), background(), cursor()
    x0, y0 = 600, 400
    for n in (18, 38, 82, 88, 59):
        pic = bg.copy()
        x = x0
        for ch in str(n):
            paste(pic, sprite(int(ch)), x, y0)
            x += quickslots.ADV[int(ch)]
        for dy in range(-18, 11, 4):
            for dx in range(-12, 17, 4):
                p = pic.copy()
                region = p[y0 + dy:y0 + dy + 19, x0 + dx:x0 + dx + 12]
                region[arrow] = (10, 10, 10)
                region[inner] = (250, 250, 250)
                got = d.read(p @ native.LUM, x0, y0)
                cut = got is not None and len(str(got)) < len(str(n)) and str(n).startswith(str(got))
                assert got is None or got == n or cut or not 1 <= n - got <= quickslots.MAX_DROP, (n, got, dx, dy)


def test_full_screen_with_side_bars_reads_the_same():
    """1920 x 1200 full screen on a 2560 x 1440 monitor: the game draws 1230 x 768 between black bars
    (measured 2026-11-17), so every place is taken from the picture, not the frame."""
    from test_native import boxed
    rng = np.random.default_rng(7)
    small = rng.integers(60, 230, (48, 77, 3)).astype(np.uint8)
    pic = np.asarray(Image.fromarray(small).resize((1230, 768), Image.BICUBIC), float)
    pic[-40:] = 120 + 60 * (np.arange(1230) % 7 == 0)[None, :, None]          # the HUD's bottom bar
    want = {4: 99, 5: 79, 7: 28, 9: 3}
    for slot, n in want.items():
        _, x, y = quickslots.count_spots((1230, 768))[slot]
        for ch in str(n):
            paste(pic, sprite(int(ch)), x, y)
            x += quickslots.ADV[int(ch)]
    f = native.trim_bars(boxed(np.clip(pic, 0, 255), (2560, 1440), 127.459, 2305.071))   # as the capture does
    assert quickslots.Digits().read_all(f) == [want.get(s) for s in range(12)]


def test_the_slots_hang_from_the_screens_middle():
    """At 16:9 (1366 wide) the slots sit 69 px further right than at 1228: half the extra width. The
    HUD is centred; the rows stay on the bottom (measured 2026-11-17, 2560 x 1440 full screen)."""
    at = {s: (x, y) for s, x, y in quickslots.count_spots((1366, 768))}
    assert at[4] == (871 + 69, 649) and at[9] == (906 + 69, 683)
    assert quickslots.slot_origin((1366, 768), 0) == (870 + 69, 596)


def test_an_icon_a_row_off_the_rule_is_still_named(tmp_path):
    """Each icon has its own anchor in the game: Warrior Potion (a thin diagonal vial) sits a row
    higher than the bottom-on-row-31 rule (measured 2026-11-17: 0.86 a row up, 0.19 at the rule's
    place, below many icons that half fit anything there), so the first pass tries a row up and down."""
    flat = (200, 200, 200)
    vial = np.zeros((28, 26, 4))
    for k in range(22):                              # a thin diagonal vial: off by a row it hardly fits
        vial[3 + k, 2 + k, :3] = (150, 60, 200) if k % 2 else (90, 230, 120)
        vial[3 + k, 2 + k, 3] = 255
    half = np.zeros((30, 27, 4))                     # icons that half fit any flat slot at the rule's place
    half[:, :, 3] = 255
    half[:, :14, :3] = flat
    others = {}
    for k in range(12):
        a = half.copy()
        a[:, 14:, :3] = (40 + 15 * k, 30, 30)
        others[2100000 + k] = (f"Item {k}", a)
    names_set = icon_files(tmp_path, {**others, 2002000: ("Warrior Potion", vial)})
    names_set.load()
    pic = background()
    x0, y0 = quickslots.slot_origin((NW, NH), 0)
    pic[y0 - 3:y0 + 34, x0 - 1:x0 + 38] = flat         # the slot: flat
    x, y = quickslots.icon_spot((NW, NH), 0, vial.shape[:2])
    paste(pic, (vial[..., :3], vial[..., 3:] / 255), x, y - 1)
    assert names(names_set, stretch(pic))[0] == "Warrior Potion"
