"""The skill answers as Emkay, and tells the story in order, in English and Danish."""
import json
import re
import sys
from pathlib import Path

import pytest
from ovos_bus_client.message import Message
from ovos_utils.fakebus import FakeBus

ROOT = Path(__file__).parent.parent
# the repository root is the package (as in ovos-skill-personal); load it by path
import importlib.util
_spec = importlib.util.spec_from_file_location("ovos_skill_about_emkay", ROOT / "__init__.py",
                                               submodule_search_locations=[str(ROOT)])
pkg = importlib.util.module_from_spec(_spec)
sys.modules["ovos_skill_about_emkay"] = pkg
_spec.loader.exec_module(pkg)

SKILL_ID = "ovos-skill-about-emkay.emkay-voice"
from ovos_skill_about_emkay.scenes import DIALOGS as SCENE_DIALOGS, FIELDS, OTHER_DIALOGS


@pytest.fixture
def skill():
    bus = FakeBus()
    spoken = []
    bus.on("speak", lambda m: spoken.append(Message.deserialize(m) if isinstance(m, str) else m))
    s = pkg.AboutEmkaySkill(bus=bus, skill_id=SKILL_ID)
    s.spoken = spoken
    # speak(wait=True) waits for the audio service; there is none here
    s.speak_dialog = (lambda orig: (lambda key, data=None, wait=False, **kw: orig(key, data, wait=False, **kw)))(s.speak_dialog)
    yield s
    s.shutdown()


def said(skill):
    return [m.data["utterance"] for m in skill.spoken]


def test_who_made_you_is_emkays_maker(skill):
    skill.handle_who_made_you(Message("x"))
    assert "Andreas Lorensen" in said(skill)[-1]


def test_name_meaning(skill):
    skill.handle_name_meaning(Message("x"))
    assert "M K" in said(skill)[-1]


def _quiet(skill, answers=()):
    """No pauses, no device to ask, and these answers to its questions."""
    skill.settings["scene_pause"] = 0
    skill.activate = lambda *a, **kw: None          # no intent service here to answer
    skill._screen = False                           # ... and no screen
    skill.device_facts = lambda message=None: {"thinks": "device", "hears": "device", "speaks": "device",
                                               "calls": 3, "skills": 40}
    answers = list(answers)
    skill.get_response = lambda dialog="", data=None, **kw: answers.pop(0) if answers else None
    skill.ask_yesno = lambda dialog, data=None: answers.pop(0) if answers else None


def test_where_i_come_from_in_order(skill):
    _quiet(skill, ["no"])
    skill.handle_origin(Message("x"))
    story = said(skill)
    assert len(story) == 8
    assert "Mycroft" in story[0] and "2015" in story[0]
    assert "Mark 1" in story[1]
    assert "Mark 2" in story[2]
    assert "M K" in story[3]
    assert "OpenVoiceOS" in story[5]
    assert "Andreas Lorensen" in story[6] and "2026" in story[6]
    assert "GitHub" in story[7]


def test_tell_me_about_yourself_asks_which_chapter(skill):
    _quiet(skill, ["the browser one", "no"])
    skill.handle_story(Message("x"))
    told = said(skill)
    assert "web browser" in told[0]            # the browser chapter, as asked
    assert any("flight mode" in t for t in told)


def test_after_a_chapter_the_next_is_offered_until_all_are_told(skill):
    _quiet(skill, ["yes", "yes"])
    skill.handle_origin(Message("x"))
    told = " ".join(said(skill))
    assert "data centre" in told and "flight mode" in told
    assert said(skill)[-1].startswith("That was my story")


def test_privacy_tells_what_is_true_here(skill):
    _quiet(skill, ["no"])
    skill.handle_privacy(Message("x"))
    told = " ".join(said(skill))
    assert "everything happens here on this device" in told
    assert "3 times" in told


def test_next_back_and_stop_while_telling(skill):
    _quiet(skill, ["no"])
    seen = []
    orig = skill.speak_dialog

    def speak(key, data=None, wait=False, **kw):
        seen.append(key)
        if key == "origin_mark1" and seen.count(key) == 1:
            skill._interrupt("back")           # "back" while the Mark 1 is told
        if key == "origin_mk":
            skill._interrupt("stop")
        return orig(key, data, wait=False, **kw)
    skill.speak_dialog = speak
    skill.handle_origin(Message("x"))
    assert seen == ["origin_mycroft", "origin_mark1", "origin_mycroft", "origin_mark1", "origin_mark2",
                    "origin_mk"]
    assert not skill._telling


def test_what_is_said_while_telling(skill):
    skill._telling = True
    assert skill._command_in("next please") == "next"
    assert skill._command_in("go back") == "back"
    assert skill._command_in("say that again") == "again"
    assert skill._command_in("what's the weather") is None
    skill._telling = False


def test_facts_from_a_satellite_say_it_thinks_at_home(skill):
    facts = pkg.AboutEmkaySkill.device_facts(skill, Message("x", context={"session": {"session_id": "abc"}}))
    assert facts == {"thinks": "home"}


LANGS = ["en-US", "da-DK", "de-DE", "nl-NL", "fr-FR", "es-ES", "it-IT",
         "pt-BR", "pt-PT", "ca-ES", "gl-ES", "eu-ES", "sv-SE", "nb-NO"]


@pytest.mark.parametrize("lang", LANGS)
def test_every_intent_has_its_answers(lang):
    """Each intent the code registers exists, and each dialog it speaks too."""
    loc = ROOT / "locale" / lang
    code = (ROOT / "__init__.py").read_text()
    for intent in loc.glob("*.intent"):
        assert f'"{intent.name}"' in code, intent.name
    for intent in ("story", "what_is_mycroft", "what_is_ovos", "name_meaning"):
        assert (loc / f"{intent}.intent").read_text(encoding="utf-8").strip(), intent
    for intent in ("origin", "privacy", "browser"):
        assert (loc / f"{intent}.intent").read_text(encoding="utf-8").strip(), intent
    for dialog in ("who_am_i", "what_am_i", "who_made_me", "when_was_i_born", "where_was_i_born",
                   "what_is_mycroft", "what_is_ovos", "name_meaning", "intro",
                   *SCENE_DIALOGS, *OTHER_DIALOGS):
        assert (loc / f"{dialog}.dialog").read_text(encoding="utf-8").strip(), dialog
    for voc in ("next", "back", "again", "no", "chapter_origin", "chapter_privacy", "chapter_browser"):
        assert (loc / f"{voc}.voc").read_text(encoding="utf-8").strip(), voc


def test_skill_json_names_this_skill():
    for f in (ROOT / "locale").glob("*/skill.json"):
        assert json.loads(f.read_text(encoding="utf-8"))["skill_id"] == SKILL_ID, f


@pytest.mark.parametrize("lang", LANGS)
def test_dialogs_only_use_known_fields(lang):
    """{name}, {creator} and {year} are all a dialog may ask for; the news,
    {groups}, {group} and {titles}."""
    for f in (ROOT / "locale" / lang).glob("*.dialog"):
        for field in re.findall(r"{(\w+)}", f.read_text(encoding="utf-8")):
            allowed = ("groups", "group", "titles") if f.name.startswith("news_") else FIELDS
            assert field in allowed, (f.name, field)


def test_the_picture_moves_on_the_screen_and_ends(skill):
    import time as _t
    skill._screen = True
    skill.gui.show_page = lambda *a, **kw: None
    skill.gui.release = lambda *a, **kw: None
    skill._show({"kind": "timeline", "year": 2016, "photo": "mark1.jpg"})
    first = skill.gui["image"]
    assert first.startswith("data:image/svg+xml;base64,")
    _t.sleep(0.6)
    assert skill.gui["image"] != first                 # a new frame
    skill._show({"kind": "face"})                      # his own face: the screen is let go
    assert not skill._gui_shown and skill._film is None


def test_here_dialogs_do_not_say_browser():
    """On a Mark II, a Pi or in the house he does not live in your browser."""
    for lang, word in (("da-DK", "browser"), ("en-US", "browser")):
        for dialog in ("who_am_i_here", "what_am_i_here"):
            text = (ROOT / "locale" / lang / f"{dialog}.dialog").read_text(encoding="utf-8")
            assert text.strip() and word not in text.lower(), (lang, dialog)


def test_danish_asks_for_his_name():
    lines = (ROOT / "locale" / "da-DK" / "who_are_you.intent").read_text(encoding="utf-8").splitlines()
    assert "hvad hedder du" in lines
