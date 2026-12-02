"""Go to's search finds people too: an NPC's name, the map they stand on, and where to circle them."""
import gamedata


def town():
    g = object.__new__(gamedata.GameData)
    g.maps = {10003060: {"id": 10003060, "name": "Subway Ticketing Booth", "street_name": "Kerning City", "is_town": True},
              90000000: {"id": 90000000, "name": "Maple Hill", "street_name": "Event", "region": "Event"}}
    g.npc_ids = {"Jake": 417, "The Ticket Gate": 418, "Event Jake": 9}
    g.npc_maps = {417: [{"map": 10003060, "x": 120, "y": 40}], 418: [{"map": 10003060, "x": 600, "y": 40}],
                  9: [{"map": 90000000, "x": 1, "y": 1}]}
    g.graph = {10003060: {}}
    g.renders = {}
    return g


def test_find_npcs_by_name_with_their_map_and_spot():
    hit = town().find_npcs("jake")[0]
    assert (hit["npc_id"], hit["npc"], hit["id"], hit["name"], hit["x"]) == (417, "Jake", 10003060, "Subway Ticketing Booth", 120)


def test_find_npcs_skips_people_no_route_reaches():
    assert "Event Jake" not in [h["npc"] for h in town().find_npcs("jake")]


def test_find_npcs_nothing_typed():
    assert town().find_npcs("  ") == []
