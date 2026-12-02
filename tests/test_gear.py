"""Gear: the best item per slot, with what the Equip window and its tooltip need, and Overall only when it beats top + bottom."""
from types import SimpleNamespace

import gamedata


def eq(i, name, slot, dex):
    return {"id": i, "name": name, "sub_category": slot, "req_job_label": "Bowman",
            "stats": {"reqLevel": 30, "incDEX": dex, "tuc": 7}}


def gear_with(top, bottom, overall=14):
    g = object.__new__(gamedata.GameData)
    g.equips = [eq(1050010, "Robe", "Overall", overall), eq(1040042, "Armor", "Top", top), eq(1060034, "Pants", "Bottom", bottom),
                {"id": 1452004, "name": "Ryden", "sub_category": "Weapon", "weapon_type": "Bow", "req_job_label": "Bowman",
                 "attack_speed_label": "Normal", "stats": {"reqLevel": 30, "incPAD": 50, "attackSpeed": 6, "tuc": 7}}]
    g.market = SimpleNamespace(items={}, cozy=SimpleNamespace(get=lambda n: None))
    return g.gear("Hunter", 33)


def test_overall_when_it_beats_top_and_bottom():
    assert gear_with(top=5, bottom=6)["overall_instead"] is True       # 42 against 15 + 18


def test_top_and_bottom_when_they_beat_the_overall():
    assert gear_with(top=9, bottom=7)["overall_instead"] is False      # 42 against 27 + 21


def test_entries_carry_id_job_and_attack_speed():
    g = gear_with(top=5, bottom=6)
    bow = [s for s in g["slots"] if s["slot"] == "Weapon"][0]["now"][0]
    assert (bow["id"], bow["job"], bow["speed_n"]) == (1452004, "Bowman", 6)


def earrings(guide, market=None, level=38):
    """Gear's earring picks at a level, with Club FM's item guide and Free Market sales counts."""
    g = object.__new__(gamedata.GameData)
    g.equips = [{"id": 1032000 + i, "name": n, "sub_category": "Earring", "req_job_label": "All",
                 "stats": {"reqLevel": 35, "incMDD": 30 - i}} for i, n in enumerate(["Lightning Earrings", "Blue Moon", "Pansy Earrings", "Cat's Eye"])]
    g.market = SimpleNamespace(items=market or {}, cozy=SimpleNamespace(get=lambda n: None))
    g.item_guide = guide
    slot = [s for s in g.gear("Hunter", level)["slots"] if s["slot"] == "Earring"]
    return [x["name"] for x in slot[0]["now"] + slot[0]["soon"]] if slot else []


GUIDE = {"Blue Moon": {"d": [["Wild Kargo", 62, None, 0, "", 0, 51]]},      # only far above you
         "Cat's Eye": {"d": [["Ligator", 32, None, 0, "", 0, 9]]}}


def test_gear_leaves_out_items_not_in_the_game():
    # Lightning Earrings: in the game files, but no drop, shop, craft, quest or sale anywhere
    assert "Lightning Earrings" not in earrings(GUIDE)


def test_gear_leaves_out_drops_far_above_your_level():
    assert "Blue Moon" not in earrings(GUIDE, level=38) and "Cat's Eye" in earrings(GUIDE, level=38)
    assert "Blue Moon" in earrings(GUIDE, level=50)          # Lv 62 is within reach from 50


def test_gear_keeps_what_sells_on_the_free_market():
    sells = {"Pansy Earrings": {"p": 9000, "p25": 8000, "st": 0.9, "sold": 3379}}
    assert "Pansy Earrings" in earrings(GUIDE, sells) and "Pansy Earrings" not in earrings(GUIDE)


def test_gear_without_the_item_guide_keeps_everything():
    assert "Lightning Earrings" in earrings({})
