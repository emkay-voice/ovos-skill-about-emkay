"""The page this skill adds to ovos-control-panel: its controlpanel.json,
its strings in every language they are written in, and the story it shows."""
import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
# the repository root is the package; load it by path
if "ovos_skill_about_emkay" not in sys.modules:
    spec = importlib.util.spec_from_file_location("ovos_skill_about_emkay", ROOT / "__init__.py",
                                                  submodule_search_locations=[str(ROOT)])
    module = importlib.util.module_from_spec(spec)
    sys.modules["ovos_skill_about_emkay"] = module
    spec.loader.exec_module(module)
skill = sys.modules["ovos_skill_about_emkay"]
PAGE = json.loads((ROOT / "controlpanel.json").read_text(encoding="utf-8"))
FACTS = {"name": "Emkay", "creator": "Andreas Lorensen", "year": 2026, "location": "Denmark"}


def test_the_page_names_files_that_exist_and_its_own_messages():
    assert PAGE["controlpanel"] == 1 and PAGE["id"] == "about-emkay"
    assert (ROOT / PAGE["icon"]).is_file() and (ROOT / PAGE["pictures"]).is_dir()
    for block in PAGE["blocks"]:
        if "query" in block:
            assert block["query"].startswith(PAGE["bus"])


#: Emkay's languages: the page and the settings are in every one of them
EMKAY = {"en-US", "da-DK", "de-DE", "nl-NL", "fr-FR", "es-ES", "it-IT", "pt-PT",
         "ca-ES", "gl-ES", "eu-ES"}   # pt-BR reads pt-PT's: both are "pt" to the panel


def labels(block):
    """Every label a block names."""
    # a list's text is a template, a text block's a label
    out = {block.get(k) for k in ("heading", "meta", "empty")} | {block.get("text") if block["type"] == "text" else None}
    out |= {block.get("split", {}).get(k) for k in ("true", "false")}
    out |= {a["label"] for a in block.get("actions", [])}
    out |= {block.get("link", {}).get("label")}
    for row in block.get("rows", []):
        out |= {row.get("label"), row.get("text"), row.get("empty")}
    return out - {None}


def test_the_page_speaks_every_language_it_is_written_in():
    files = {p.parent.name: json.loads(p.read_text(encoding="utf-8"))
             for p in (ROOT / "locale").glob("*/controlpanel.json")}
    keys = set(files["en-US"])
    meta = json.loads((ROOT / "settingsmeta.json").read_text(encoding="utf-8"))["skillMetadata"]["sections"]
    settings = {f"settings.{f['name']}" for s in meta for f in s["fields"] if f["name"].startswith("news_")}
    settings |= {"settings.section.News from Emkay", "settings.section.Telling about Emkay",
                 "settings.offer_next", "settings.scene_pause"}
    used = set().union(*map(labels, PAGE["blocks"])) | {PAGE["title"]}
    assert used | settings == keys
    assert EMKAY <= set(files)
    for lang, table in files.items():
        # Emkay's languages have it all; the others, what is translated (English for the rest)
        assert set(table) == keys if lang in EMKAY else set(table) <= keys, lang
        assert all(text.strip() for text in table.values()), lang


def test_the_story_is_told_with_its_pictures():
    parts = skill.story("da-dk", FACTS)
    assert [p["title"] for p in parts] == ["Mycroft", "Mark 1", "Mark 2", "M K", "2023", "OpenVoiceOS",
                                           "Emkay", "GitHub"]
    assert "Andreas Lorensen" in parts[6]["text"] and "{" not in parts[6]["text"]
    for part in parts:
        assert "image" not in part or (ROOT / "gui" / "images" / part["image"]).is_file()
    # there is no free picture of the Mark 2 yet (CREDITS.md): it is drawn
    assert all("image" in p for p in parts) and parts[1]["image"] == "mark1.png"


@pytest.mark.parametrize("lang, folder", [("da-dk", "da-dk"), ("de-at", "de-de"), ("xx-yy", "en-us"), ("", "en-us")])
def test_a_language_falls_back_to_its_family_then_english(lang, folder):
    assert skill.story_folder(lang).name.lower() == folder


def test_the_skill_answers_the_pages_question():
    from types import SimpleNamespace
    from ovos_bus_client.message import Message
    sent = []
    me = SimpleNamespace(bus=SimpleNamespace(emit=sent.append), lang="en-us", facts=FACTS)
    skill.AboutEmkaySkill.handle_page_story(me, Message("ovos.about-emkay.story"))
    assert sent and sent[0].msg_type == "ovos.about-emkay.story.response"
    assert [p["id"] for p in sent[0].data["parts"]][0] == "mycroft"


def test_the_page_says_which_emkay_this_is_and_nothing_on_another_ovos(monkeypatch):
    monkeypatch.setenv("EMKAY_BUILD", json.dumps({"version": "0.4.2", "built": "2026-12-17T21:35:47Z", "build": "521"}))
    assert skill.emkay_build() == {"version": "0.4.2", "built": 1797543347}
    monkeypatch.setenv("EMKAY_BUILD", "not json")
    assert skill.emkay_build() == {}
    monkeypatch.delenv("EMKAY_BUILD")
    assert skill.emkay_build() == {}


def test_every_link_on_the_page_is_https():
    links = [b["link"]["url"] for b in PAGE["blocks"] if "link" in b]
    assert links and all(u.startswith("https://") for u in links)
