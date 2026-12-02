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
