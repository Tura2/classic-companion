"""Picture links into the OSMS datamine. On 2026-12-09 its monster and map pictures moved off GitHub
to its own asset server (the GitHub links answer 404); item, NPC, skill and map-mark pictures stayed."""
from pathlib import Path
from types import SimpleNamespace

import gamedata

ASSETS = "https://assets.osmsdataexplorer.com/data/"


def test_monster_pictures_come_from_the_asset_server():
    d = SimpleNamespace(monsters=[{"id": 35, "thumbnail": "40ff0da91faabc091a6bbc044a046d35"}])
    assert gamedata.GameData.mob_img(d, 35) == ASSETS + "images/monsters/40ff0da91faabc091a6bbc044a046d35.png"


def test_map_pictures_come_from_the_asset_server():
    d = SimpleNamespace(renders={"100000000": "a083fe5740eacce4dea220e1d8bd1e89"})
    assert gamedata.GameData.render_url(d, 100000000) == ASSETS + "maps/a083fe5740eacce4dea220e1d8bd1e89.webp"


def test_no_link_left_to_the_moved_folders_on_github():
    src = Path(gamedata.__file__).read_text(encoding="utf-8")
    assert '{OSMS}images/' not in src and '{OSMS}maps/' not in src
