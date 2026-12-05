"""News from Emkay: what is new, in which groups, told once, in every language."""
import importlib.util
import sys
import time
from pathlib import Path

import pytest
from ovos_bus_client.message import Message
from ovos_utils.fakebus import FakeBus

ROOT = Path(__file__).parent.parent
if "ovos_skill_about_emkay" not in sys.modules:
    spec = importlib.util.spec_from_file_location("ovos_skill_about_emkay", ROOT / "__init__.py",
                                                  submodule_search_locations=[str(ROOT)])
    module = importlib.util.module_from_spec(spec)
    sys.modules["ovos_skill_about_emkay"] = module
    spec.loader.exec_module(module)
pkg = sys.modules["ovos_skill_about_emkay"]
news = pkg

NOW = time.time()
iso = lambda days: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(NOW - days * 86400))
NEWS = {
    "groups": [{"id": "announcements", "name": "Announcements"}, {"id": "ideas", "name": "Ideas"},
               {"id": "brand-new", "name": "Brand new"}],
    "items": [
        {"id": 3, "group": "ideas", "title": "A bigger face 😀", "created": iso(1)},
        {"id": 2, "group": "announcements", "title": "Emkay Blocks is here", "created": iso(2),
         "speak": {"en": "Emkay Blocks is here.", "da": "Emkay Blocks er her.", "pt-PT": "Chegou."},
         "titles": {"da": "Emkay Blocks er her"}},
        {"id": 1, "group": "announcements", "title": "Welcome", "created": iso(90)},
        {"id": 4, "group": "brand-new", "title": "Something", "created": iso(1)},
    ],
}
LANGS = ["en-US", "da-DK", "de-DE", "nl-NL", "fr-FR", "es-ES", "it-IT", "pt-BR", "pt-PT",
         "ca-ES", "gl-ES", "eu-ES", "sv-SE", "nb-NO"]


def test_announcements_are_followed_until_told_otherwise():
    assert news.followed({}) == {"announcements"}
    assert news.followed({"news_follow_ideas": "true", "news_follow_announcements": False}) == {"ideas"}


def test_new_is_unheard_fresh_and_followed_oldest_first():
    groups = {"announcements", "ideas"}
    assert [i["id"] for i in news.unheard(NEWS["items"], groups, set(), NOW)] == [2, 3]
    assert [i["id"] for i in news.unheard(NEWS["items"], groups, {2}, NOW)] == [3]
    assert news.unheard(NEWS["items"], {"polls"}, set(), NOW) == []


def test_groups_are_told_in_their_order_unknown_ones_last():
    assert list(news.by_group(NEWS["items"])) == ["announcements", "ideas", "brand-new"]


def test_spoken_in_the_language_then_its_kind_then_english():
    item = NEWS["items"][1]
    assert news.spoken(item, "da-DK") == "Emkay Blocks er her."
    assert news.spoken(item, "pt-BR") == "Chegou."
    assert news.spoken(item, "de-DE") == "Emkay Blocks is here."
    assert news.spoken(NEWS["items"][0], "en-US") == ""


def test_heard_is_kept_on_the_device(tmp_path):
    news.Heard(tmp_path).hear([2, 3])
    assert news.Heard(tmp_path).heard == {2, 3}


@pytest.mark.parametrize("lang", LANGS)
def test_every_language_has_its_words(lang):
    folder = ROOT / "locale" / lang
    for name in ["whats_new.intent", "news_none.dialog", "news_offline.dialog", "news_where.dialog",
                 "news_titles.dialog", "news_at_start.dialog", "news_and.dialog",
                 "news_collection.voc", "news_kind.voc"]:
        assert (folder / name).read_text(encoding="utf-8").strip(), (lang, name)
    assert "{groups}" in (folder / "news_where.dialog").read_text(encoding="utf-8")
    titles = (folder / "news_titles.dialog").read_text(encoding="utf-8")
    assert "{group}" in titles and "{titles}" in titles
    values = dict(l.split(",", 1) for l in (folder / "groups.value").read_text(encoding="utf-8").splitlines())
    assert set(values) == set(news.GROUPS), lang


@pytest.fixture
def skill(tmp_path, monkeypatch):
    bus = FakeBus()
    spoken = []
    bus.on("speak", lambda m: spoken.append(Message.deserialize(m) if isinstance(m, str) else m))
    s = pkg.AboutEmkaySkill(bus=bus, skill_id="ovos-skill-about-emkay.emkay-voice")
    for key in [k for k in s.settings if k.startswith("news_")]:   # from an earlier test
        del s.settings[key]
    s.heard = news.Heard(tmp_path)
    s._news_cache = (time.time(), NEWS)
    s.spoken = spoken
    monkeypatch.setattr(s, "speak", lambda text, *a, **kw: spoken.append(Message("speak", {"utterance": text})))
    s.speak_dialog = (lambda orig: (lambda key, data=None, wait=False, **kw: orig(key, data, wait=False, **kw)))(s.speak_dialog)
    yield s
    s.shutdown()


def said(skill):
    return [m.data["utterance"] for m in skill.spoken]


def test_whats_new_tells_where_reads_announcements_and_names_the_rest(skill):
    skill.settings["news_follow_ideas"] = True
    skill.handle_whats_new(Message("x"))
    out = said(skill)
    assert out[0] == "There is something new in Announcements and Ideas."
    assert out[1] == "Emkay Blocks is here."
    assert out[2] == "In Ideas: A bigger face."
    skill.spoken.clear()
    skill.handle_whats_new(Message("x"))
    assert said(skill)[0] in ("There is nothing new from Emkay.", "Nothing new from Emkay right now.")


def test_offline_says_so(skill):
    skill._news_cache = None
    skill.news = lambda: None
    skill.handle_whats_new(Message("x"))
    assert said(skill) == ["I can't get the news from Emkay right now."]


def test_the_page_lists_the_followed_groups_new_first(skill):
    sent = []
    skill.bus.emit = sent.append
    skill.handle_page_news(Message("ovos.about-emkay.news"))
    items = sent[-1].data["items"]
    assert [(i["id"], i["new"], i["group"]) for i in items] == [(2, True, "Announcements"), (1, False, "Announcements")]


def test_read_the_news_from_emkay_only_when_emkay_is_named(skill):
    sent = []
    skill.bus.emit = sent.append
    skill.handle_read_search(Message("ovos.common_reading.search", {"lang": "en-US", "phrase": ""}))
    assert not sent
    skill.handle_read_search(Message("ovos.common_reading.search", {"lang": "en-US", "collection_hint": "emkay"}))
    assert sent[-1].data["content_id"] == "2"
    skill.handle_read_fetch(Message("x", {"content_id": "2", "lang": "da-DK"}))
    assert sent[-1].data["paragraphs"] == ["Emkay Blocks er her."]
    assert 2 in skill.heard.heard


def test_a_title_in_the_language_when_the_post_gives_one_without_emoji():
    assert news.title(NEWS["items"][1], "da-DK") == "Emkay Blocks er her"
    assert news.title(NEWS["items"][1], "de-DE") == "Emkay Blocks is here"
    assert news.title(NEWS["items"][0], "da-DK") == "A bigger face"
