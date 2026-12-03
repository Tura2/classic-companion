"""Quests stay in the tab the game last showed them in: a weekly quest taken again, or one a misread
put in Done, is In progress again once the game's In Progress tab shows it."""
import gamedata
import sniper


def test_in_progress_takes_a_quest_out_of_done():
    active, done = sniper.seen_in_progress([], ["10", "20"], [{"name": "Vicious in Need of Help", "id": "20"}])
    assert active == [{"name": "Vicious in Need of Help", "id": "20"}] and done == ["10"]


def test_in_progress_adds_each_quest_once():
    have = [{"name": "A", "id": "1"}]
    active, done = sniper.seen_in_progress(have, [], [{"name": "A", "id": "1"}, {"name": "B", "id": "2"}])
    assert [a["id"] for a in active] == ["1", "2"] and done == []


def board(*quests):
    g = object.__new__(gamedata.GameData)
    g.quest_list = [{"id": i, "name": f"Quest {i}", "region": "Henesys", "level_min": 10, "requirements_list": reqs}
                    for i, reqs in quests]
    g.quest_entry = lambda q, fam, own, done: {"id": str(q["id"]), "needs": [], "score": 0, "region": q["region"], "level": 10}
    return g


def test_a_later_step_done_means_the_earlier_one_is_done():
    # 2 needs 1 done first: an old "in progress" for 1 that Companion never saw finish stays out of the way
    g = board((1, []), (2, [{"type": "quest", "id": 1, "state": 2, "name": "Quest 1"}]))
    tabs = g.quests(30, "Hunter", done=["2"], active=["1"])
    assert tabs["active"] == [] and {e["id"] for e in tabs["done"]} == {"1", "2"}


def test_a_quest_done_and_in_progress_is_done():
    # both lists name it: the Completed tab took it out of progress, so it shows once, as done
    tabs = board((1, [])).quests(30, "Hunter", done=["1"], active=["1"])
    assert tabs["active"] == [] and [e["id"] for e in tabs["done"]] == ["1"]


# the game's In Progress tab read whole (2026-12-03: Companion had 20 in progress, the game 6)
CHAINS = {"Legend of the Snail": ["30", "31", "32"], "Caretaker's Ledger": ["40", "41"]}
NAMES = {"30": "The Old Snail", "31": "Hero of the Story", "32": "Snail Hunt", "40": "The Filing Error", "41": "Chief Stan's Signature"}


def test_the_whole_list_is_exactly_your_quests():
    stale = [{"name": "Planting Trees", "id": "9"}, {"name": "Arwen and the Glass Shoe", "id": "1"}]
    got = sniper.whole_in_progress(stale, [], [{"name": "Arwen and the Glass Shoe", "id": "1"}], [], CHAINS, NAMES)
    assert got == [{"name": "Arwen and the Glass Shoe", "id": "1"}]


def test_a_line_keeps_its_quest_already_going():
    have = [{"name": "Snail Hunt", "id": "32"}, {"name": "The Filing Error", "id": "40"}]
    got = sniper.whole_in_progress(have, ["30", "31"], [], ["Legend of the Snail"], CHAINS, NAMES)
    assert got == [{"name": "Snail Hunt", "id": "32"}]       # Caretaker's Ledger isn't in the list: gone


def test_a_line_with_none_going_adds_its_step():
    got = sniper.whole_in_progress([], ["30"], [], ["Legend of the Snail"], CHAINS, NAMES)
    assert got == [{"name": "Hero of the Story", "id": "31"}]


def test_a_quest_seen_is_added_once():
    got = sniper.whole_in_progress([], [], [{"name": "A", "id": "1"}, {"name": "A", "id": "1"}], [], CHAINS, NAMES)
    assert got == [{"name": "A", "id": "1"}]


# what a quest asks for: where an item comes from when the wiki names no monster for it
def stand_in():
    from types import SimpleNamespace
    g = object.__new__(gamedata.GameData)
    g.market = SimpleNamespace(items={})
    g.drops = {}
    g.item_guide = {"Arwen's Glass Shoe": {"d": [["Fire Boar", 32, None, 0, "", 0, 30]]},
                    "Silver Ingot": {"c": [["Smithing", 4, [["Silver Ore", 5]], 400, 1, None]]}}
    g.mob_maps = {30: {"map": 10004115, "name": "The Burnt Land V", "count": 26}}
    g.mob_ids = {}
    g.item_img = lambda name: None
    g.reward_items = lambda q, fam: ([], 0)
    g.npc_place = lambda npc: None
    g.quest_text = lambda q: (None, None)
    g.wiki_quest = lambda name: None
    return g


def item_quest(item):
    return {"id": 1, "name": "Q", "region": "Ellinia", "level_min": 29, "npc_name": "Arwen the Fairy", "npc_id": None,
            "requirements_list": [{"type": "item", "name": item, "count": 1, "label": f"{item} x 1"}]}


def test_an_item_the_wiki_has_no_drop_for_takes_the_item_guides():
    t = stand_in().quest_entry(item_quest("Arwen's Glass Shoe"), "archer", None, [])["todo"][0]
    assert [d["monster"] for d in t["drops"]] == ["Fire Boar"] and t["where"]["name"] == "The Burnt Land V"


def test_a_crafted_item_says_how():
    t = stand_in().quest_entry(item_quest("Silver Ingot"), "archer", None, [])["todo"][0]
    assert t["drops"] == [] and t["craft"] == {"skill": "Smithing", "level": 4, "from": [["Silver Ore", 5]]}
