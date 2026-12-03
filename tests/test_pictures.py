"""The pictures: every scene of every chapter draws, at any moment, as a
small SVG with no words but names and numbers; and the scenes pick what
they say from what is true on the device."""
import importlib.util
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
if "ovos_skill_about_emkay" not in sys.modules:
    spec = importlib.util.spec_from_file_location("ovos_skill_about_emkay", ROOT / "__init__.py",
                                                  submodule_search_locations=[str(ROOT)])
    module = importlib.util.module_from_spec(spec)
    sys.modules["ovos_skill_about_emkay"] = module
    spec.loader.exec_module(module)
from ovos_skill_about_emkay import drawing, scenes  # noqa: E402

FACTS = {"thinks": "device", "hears": "device", "speaks": "device", "calls": 3, "local_only": True,
         "stored_mb": 412.4, "skills": 38}
VISUALS = [v for rows in scenes.SCENES.values() for _, _, v in rows]


@pytest.mark.parametrize("visual", VISUALS, ids=lambda v: v["kind"] + str(v.get("year", "")))
@pytest.mark.parametrize("t", [0, 0.7, 2.5, 6, 30])
def test_every_picture_draws(visual, t):
    svg = drawing.frame(visual, t, FACTS)
    ET.fromstring(svg)                                    # well-formed
    words = re.findall(r">([^<>]+)</text>", svg)
    assert all(re.fullmatch(r"[0-9A-Z][0-9A-Za-z ]*", w) for w in words), words


def test_the_pictures_are_small():
    """No picture over 25 kB, the four the frames carry included; all of
    them together less than the old pictures' 490 kB by far."""
    sizes = [p.stat().st_size for p in (ROOT / "gui" / "images").iterdir()]
    assert max(sizes) < 25_000 and sum(sizes) < 60_000


def test_the_scenes_follow_the_facts():
    here = [s["dialog"] for s in scenes.told("privacy", FACTS)]
    assert "privacy_where_device" in here and "privacy_today" in here and "privacy_local_only" in here
    server = [s["dialog"] for s in scenes.told("privacy", {"hears": "server", "speaks": "device"})]
    assert "privacy_where_server" in server and "privacy_today" not in server
    browser = [s["dialog"] for s in scenes.told("browser", {"hears": "server"})]
    assert "browser_offline_server" in browser and "browser_try" not in browser
    home = [s["dialog"] for s in scenes.told("privacy", {"thinks": "home"})]
    assert "privacy_where_home" in home
    assert [s["dialog"] for s in scenes.told("browser", {})][-1] == "browser_try"


def test_a_photo_zooms_slowly_and_the_timeline_grows():
    v = {"kind": "timeline", "year": 2016, "photo": "mark1.jpg"}
    assert drawing.frame(v, 1) != drawing.frame(v, 5)
    assert "data:image/jpeg;base64," in drawing.frame(v, 3)
