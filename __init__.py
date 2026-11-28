"""About Emkay: who the assistant is and where it comes from.

Emkay's own version of ovos-skill-personal. It answers the same questions,
with the same intents and translations (taken from ovos-skill-personal,
Apache-2.0), but as Emkay, and it tells the story behind the name: Mycroft's
Mark 1 and Mark 2 (MK1, MK2), the OpenVoiceOS community that carried the
work on, and Emkay, OpenVoiceOS in a browser. While it talks, the screen
shows the logo of the part it is talking about.

It also tells what is new in Emkay Discussions ("what's new in Emkay?"),
in the groups the person follows, and reads the announcements for the
common reading pipeline ("read the announcements from Emkay"); see News from Emkay
below.

Emkay blacklists ovos-skill-personal, so the two do not answer the same
question. On any other OpenVoiceOS install it can replace it the same way.

Settings (as in ovos-skill-personal):
    assistant_name   "Emkay"
    creator          "Andreas Lorensen"
    year_of_birth    2026
(Where it was born, Denmark, is in each language's dialog, so it reads
right in every language.)
"""
import json
import time
import unicodedata
from datetime import datetime
from difflib import SequenceMatcher
from os.path import dirname, isfile, join
from pathlib import Path

import requests
from ovos_bus_client.message import Message
from ovos_utils import classproperty
from ovos_utils.process_utils import RuntimeRequirements
from ovos_workshop.decorators import intent_handler
from ovos_workshop.skills import OVOSSkill

#: the story, in order: (dialog, picture, title on the screen)
STORY = (
    ("story_mycroft", "mycroft.png", "Mycroft"),
    ("story_mark1", "mark1.png", "Mark 1"),
    ("story_mark2", "mark2.png", "Mark 2"),
    ("story_ovos", "ovos.png", "OpenVoiceOS"),
    ("story_emkay", "emkay.png", "Emkay"),
)


#: the skill's own folder: its dialogs and pictures
HERE = Path(__file__).resolve().parent


def story_folder(lang: str) -> Path:
    """The locale folder the story is read from for ``lang``: the language
    itself, then the same language in another country, then English."""
    root = HERE / "locale"
    lang = (lang or "en-us").lower()
    folders = {p.name.lower(): p for p in root.iterdir() if p.is_dir()}
    if lang in folders:
        return folders[lang]
    base = lang.split("-")[0]
    for name, path in sorted(folders.items()):
        if name.split("-")[0] == base and (path / "story_mycroft.dialog").is_file():
            return path
    return folders["en-us"]


def first_line(path: Path) -> str:
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            return line
    return ""


def story(lang: str, facts: dict) -> list[dict]:
    """The five parts of the story, each with the picture it shows (or
    none), for the control panel's page."""
    folder = story_folder(lang)
    parts = []
    for dialog, image, title in STORY:
        path = folder / f"{dialog}.dialog"
        if not path.is_file():
            path = story_folder("en-us") / f"{dialog}.dialog"
        text = first_line(path)
        for key, value in facts.items():
            text = text.replace("{" + key + "}", str(value))
        part = {"id": dialog, "title": title, "text": text}
        if (HERE / "gui" / "images" / image).is_file():
            part["image"] = image
        parts.append(part)
    return parts


# -- news from Emkay ------------------------------------------------------------
#
# News from Emkay: what is new in Emkay Discussions, the way
# https://emkay.ai/news.json has it (emkay-voice.github.io, tools/news.mjs).
#
# GitHub wants a token to read Discussions, so the site reads them every hour
# and the skill reads the site. A thread is new when it is in a group the
# person follows, they have not heard it yet, and it is less than a month old
# (so the first time, they do not hear the whole history). What has been heard
# is kept on the device, in the skill's own folder; nothing is sent anywhere.
#
# Everything here is plain functions, so it can be tested without a bus.

NEWS_URL = "https://emkay.ai/news.json"

#: Emkay Discussions' groups (the categories' slugs), in the order they are spoken
GROUPS = ["announcements", "general", "ideas", "polls", "emkay-help", "store-skills",
          "emkay-home-help", "home-assistant", "skill-development", "plugins-voices",
          "translations", "show-and-tell"]

#: followed until the person says otherwise
FOLLOWED = {"announcements"}

#: a thread older than this is never new
NEW_FOR = 30 * 24 * 3600

#: read in full: the rest are told by their titles
READ_ALOUD = {"announcements"}


def setting_name(group: str) -> str:
    return f"news_follow_{group}"


def followed(settings: dict) -> set:
    """The groups the person follows: a checkbox per group in the settings
    ("true", true, "false", false or not there)."""
    out = set()
    for group in GROUPS:
        value = settings.get(setting_name(group))
        if value is None:
            value = group in FOLLOWED
        if str(value).lower() in ("true", "1", "yes", "on"):
            out.add(group)
    return out


def when(item: dict) -> float:
    try:
        return datetime.fromisoformat(item["created"].replace("Z", "+00:00")).timestamp()
    except (KeyError, ValueError, AttributeError):
        return 0.0


def fresh(items: list, groups: set, now: float = None) -> list:
    """The threads in the followed groups that are less than a month old, newest first."""
    now = time.time() if now is None else now
    return sorted((i for i in items if i.get("group") in groups and now - when(i) < NEW_FOR),
                  key=when, reverse=True)


def unheard(items: list, groups: set, heard: set, now: float = None) -> list:
    """What is new: fresh threads not heard yet, oldest first (told in order)."""
    return list(reversed([i for i in fresh(items, groups, now) if i.get("id") not in heard]))


def by_group(items: list) -> dict:
    """{group: [threads]}, the groups in the order they are spoken."""
    out = {}
    for group in GROUPS:
        found = [i for i in items if i.get("group") == group]
        if found:
            out[group] = found
    for i in items:   # a group the skill does not know yet: last
        if i.get("group") not in GROUPS:
            out.setdefault(i.get("group"), []).append(i)
    return out


def title(item: dict, lang: str) -> str:
    """A thread's title in `lang` when the post gives one (title.<lang>:), else
    its own; without emoji, to be said."""
    return plain(in_lang(item.get("titles") or {}, lang) or item.get("title", ""))


def spoken(item: dict, lang: str) -> str:
    """What Emkay says about a thread in `lang`: its own words for the
    language, then for another of its kind (pt-BR, pt-PT), then English;
    none, and it is just the title."""
    return in_lang(item.get("speak") or {}, lang)


def in_lang(said: dict, lang: str) -> str:
    """{lang: text}: the language, another of its kind (pt-BR, pt-PT), English, or ""."""
    lang = (lang or "en").replace("_", "-")
    base = lang.split("-")[0].lower()
    for key in [k for k in said if k.lower() == lang.lower()] + [k for k in said if k.split("-")[0] == base] + ["en"]:
        if said.get(key):
            return said[key]
    return ""


def plain(title: str) -> str:
    """A title to say: without emoji and other symbols ("Welcome 👋")."""
    return " ".join("".join(c for c in title if unicodedata.category(c) not in ("So", "Sk", "Cs")).split())


def group_names(lang: str) -> dict:
    """{group: its name} in a language (locale/<lang>/groups.value), as
    story_folder finds it: the language, another of its kind, English."""
    root = HERE / "locale"
    lang = (lang or "en-us").lower()
    folders = {p.name.lower(): p for p in root.iterdir() if (p / "groups.value").is_file()}
    folder = folders.get(lang) or next((p for n, p in sorted(folders.items()) if n.split("-")[0] == lang.split("-")[0]),
                                       folders["en-us"])
    lines = (folder / "groups.value").read_text(encoding="utf-8").splitlines()
    return dict(line.split(",", 1) for line in lines if "," in line)


class Heard:
    """The threads heard on this device, and the ones it already said there
    is news about at start: a small JSON file in the skill's own folder."""

    def __init__(self, folder):
        self.path = Path(folder) / "news_heard.json"
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            data = {}
        self.heard = set(data.get("heard", []))
        self.told = set(data.get("told", []))

    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps({"heard": sorted(self.heard), "told": sorted(self.told)}),
                             encoding="utf-8")

    def hear(self, ids):
        self.heard |= set(ids)
        self.save()


class AboutEmkaySkill(OVOSSkill):

    def initialize(self):
        # the control panel's page (controlpanel.json) asks for the story
        self.add_event("ovos.about-emkay.story", self.handle_page_story, speak_errors=False)
        # news from Emkay: what's new in Emkay Discussions (above)
        self._news_cache = None
        self.heard = Heard(self.file_system.path)
        self.add_event("ovos.about-emkay.news", self.handle_page_news, speak_errors=False)
        self.add_event("ovos.about-emkay.news.read", self.handle_page_news_read, speak_errors=False)
        # ... and something to read for the reading pipeline: "read the announcements from Emkay"
        self.add_event("ovos.common_reading.search", self.handle_read_search)
        self.add_event(f"ovos.common_reading.fetch_content.{self.skill_id}", self.handle_read_fetch)
        self.add_event("ovos.common_reading.ping", self.handle_read_ping)
        self.add_event("ovos.common_reading.vocabulary.get", self.handle_read_vocabulary)
        self.handle_read_vocabulary()
        if str(self.settings.get("news_at_start", False)).lower() == "true":
            self.schedule_event(self.tell_news_at_start, 60, name="news_at_start")

    def handle_page_story(self, message: Message):
        self.bus.emit(message.response({"parts": story(self.lang, self.facts)}))

    @classproperty
    def runtime_requirements(self):
        # all answers are local but the news, which says so when it cannot
        # get it; nothing needs a network or a screen to load
        return RuntimeRequirements(internet_before_load=False,
                                   network_before_load=False,
                                   gui_before_load=False,
                                   requires_internet=False,
                                   requires_network=False,
                                   requires_gui=False,
                                   no_internet_fallback=True,
                                   no_network_fallback=True,
                                   no_gui_fallback=True)

    @property
    def facts(self) -> dict:
        """The values the dialogs fill in, from the settings."""
        return {
            "name": self.settings.get("assistant_name") or "Emkay",
            "creator": self.settings.get("creator") or "Andreas Lorensen",
            "year": self.settings.get("year_of_birth") or 2026,
            # only ovos-skill-personal's dialogs in languages Emkay does
            # not ship still ask for it; Emkay's say Denmark in their language
            "location": "Denmark",
        }

    # -- the screen ----------------------------------------------------------

    def picture(self, image: str, title: str):
        """Show `image` from gui/images with `title`; just the title when the
        picture is not there (there is no free picture of the Mark 2 yet,
        see CREDITS.md)."""
        path = join(dirname(__file__), "gui", "images", image)
        if isfile(path):
            self.gui.show_image(path, title=title, fill="PreserveAspectFit",
                                override_idle=30)
        else:
            self.gui.show_text(title, title=title, override_idle=30)

    def say(self, dialog: str, image: str = None, title: str = None, wait=False):
        if image and self.gui.connected:
            self.picture(image, title or self.facts["name"])
        self.speak_dialog(dialog, self.facts, wait=wait)

    # -- the questions ovos-skill-personal answers ---------------------------

    @intent_handler("who_are_you.intent")
    def handle_who_are_you(self, message: Message):
        self.say("who_am_i", "emkay.png")

    @intent_handler("what_are_you.intent")
    def handle_what_are_you(self, message: Message):
        self.say("what_am_i", "emkay.png")

    @intent_handler("who_made_you.intent")
    def handle_who_made_you(self, message: Message):
        self.say("who_made_me", "emkay.png")

    @intent_handler("when_were_you_born.intent")
    def handle_when_were_you_born(self, message: Message):
        self.say("when_was_i_born")

    @intent_handler("where_were_you_born.intent")
    def handle_where_were_you_born(self, message: Message):
        self.say("where_was_i_born")

    # -- Emkay's own ---------------------------------------------------------

    @intent_handler("story.intent")
    def handle_story(self, message: Message):
        """The whole story, one part per picture. Languages without the story
        (only the questions above are translated everywhere) get who_am_i."""
        if not self.dialog_renderer or "story_mycroft" not in self.dialog_renderer.templates:
            return self.handle_who_are_you(message)
        for dialog, image, title in STORY:
            self.say(dialog, image, title, wait=True)
        self.gui.release()

    @intent_handler("what_is_mycroft.intent")
    def handle_what_is_mycroft(self, message: Message):
        self.say("what_is_mycroft", "mycroft.png", "Mycroft")

    @intent_handler("what_is_ovos.intent")
    def handle_what_is_ovos(self, message: Message):
        self.say("what_is_ovos", "ovos.png", "OpenVoiceOS")

    @intent_handler("name_meaning.intent")
    def handle_name_meaning(self, message: Message):
        self.say("name_meaning", "emkay.png")

    # -- news from Emkay -----------------------------------------------------

    def news(self):
        """news.json from emkay.ai, read at most every ten minutes; what was
        read before when it cannot be read now; None when there is nothing."""
        if self._news_cache and time.time() - self._news_cache[0] < 600:
            return self._news_cache[1]
        try:
            r = requests.get(NEWS_URL, timeout=10)
            r.raise_for_status()
            data = r.json()
        except Exception as e:  # offline, or the site is down
            self.log.info(f"no news from {NEWS_URL}: {e}")
            return self._news_cache[1] if self._news_cache else None
        self._news_cache = (time.time(), data)
        return data

    def group_name(self, group: str, news: dict, lang: str = None) -> str:
        """A group's name in the language spoken: groups.value, else its name in Discussions."""
        names = group_names(lang or self.lang)
        if group in names:
            return names[group]
        return next((g["name"] for g in news.get("groups", []) if g.get("id") == group), group)

    def join(self, words: list) -> str:
        """a, b and c – in the language spoken."""
        if len(words) < 2:
            return "".join(words)
        word = self.dialog_renderer.render("news_and", {}) if self.dialog_renderer else "and"
        return f"{', '.join(words[:-1])} {word} {words[-1]}"

    def tell(self, item: dict):
        """One thread: what Emkay says about it, or its title; the title on the screen."""
        if self.gui.connected:
            self.gui.show_text(title(item, self.lang), title="Emkay", override_idle=20)
        self.speak(spoken(item, self.lang) or title(item, self.lang), wait=True)

    @intent_handler("whats_new.intent")
    def handle_whats_new(self, message: Message):
        """What is new in the groups followed: where there is news, then the
        announcements read aloud and the other groups' titles. It is heard then."""
        news = self.news()
        if news is None:
            return self.speak_dialog("news_offline")
        new = unheard(news.get("items", []), followed(self.settings), self.heard.heard)
        if not new:
            return self.speak_dialog("news_none")
        self.heard.hear(i["id"] for i in new)   # now, so asking again while it talks is not told twice
        groups = by_group(new)
        self.speak_dialog("news_where", {"groups": self.join([self.group_name(g, news) for g in groups])},
                          wait=True)
        for group, items in groups.items():
            items = items[-3:]
            if group in READ_ALOUD:
                for item in items:
                    self.tell(item)
            else:
                self.speak_dialog("news_titles", {"group": self.group_name(group, news),
                                                  "titles": self.join([title(i, self.lang) for i in items])},
                                  wait=True)

    def tell_news_at_start(self, message: Message = None):
        """Once, a minute after Emkay starts: there is news, if there is any
        not told about before (news_at_start in the settings)."""
        news = self.news()
        if news is None:
            return
        new = [i["id"] for i in unheard(news.get("items", []), followed(self.settings), self.heard.heard)]
        if set(new) - self.heard.told:
            self.speak_dialog("news_at_start")
            self.heard.told |= set(new)
            self.heard.save()

    # the control panel's page: the news of the groups followed, new and heard

    def handle_page_news(self, message: Message):
        news = self.news() or {}
        groups = followed(self.settings)
        new = {i["id"] for i in unheard(news.get("items", []), groups, self.heard.heard)}
        items = [{"id": i["id"], "title": title(i, self.lang), "group": self.group_name(i.get("group"), news),
                  "created": int(when(i)), "new": i["id"] in new}
                 for i in news.get("items", []) if i.get("group") in groups][:30]
        self.bus.emit(message.response({"items": items}))

    def handle_page_news_read(self, message: Message):
        news = self.news() or {}
        item = next((i for i in news.get("items", []) if str(i.get("id")) == str(message.data.get("id"))), None)
        if item:
            self.tell(item)
            self.heard.hear([item["id"]])
        self.bus.emit(message.response({"ok": bool(item)}))

    # something to read: "read the announcements from Emkay" (ovos-common-reading-pipeline-plugin)

    def read_langs(self):
        return sorted(p.name for p in (HERE / "locale").iterdir() if (p / "news_kind.voc").is_file())

    def handle_read_search(self, message: Message):
        """Only when Emkay is named ("the announcements from Emkay"): the announcement
        whose title is asked for, or the newest one."""
        lang = message.data.get("lang") or self.lang
        hint = (message.data.get("collection_hint") or "").lower()
        names = self.voc_list("news_collection", lang) or []
        if not hint or max([SequenceMatcher(None, hint, n).ratio() for n in names] or [0]) < 0.85:
            return
        items = [i for i in (self.news() or {}).get("items", []) if i.get("group") in READ_ALOUD]
        if not items:
            return
        phrase = (message.data.get("phrase") or "").lower()
        if phrase:
            sure, item = max(((SequenceMatcher(None, phrase, i.get("title", "").lower()).ratio(), i) for i in items),
                             key=lambda x: x[0])
            if sure < 0.6:
                sure, item = 0.7, items[0]
        else:
            sure, item = 0.9, items[0]
        self.bus.emit(message.reply("ovos.common_reading.search.response", {
            "skill_id": self.skill_id, "content_id": str(item["id"]), "title": title(item, lang),
            "collection": "Emkay", "confidence": round(sure, 2)}))

    def handle_read_fetch(self, message: Message):
        """The announcement, a sentence at a time; it is heard then."""
        news = self.news() or {}
        item = next((i for i in news.get("items", []) if str(i.get("id")) == str(message.data.get("content_id"))), {})
        lang = message.data.get("lang") or self.lang
        text = spoken(item, lang) or title(item, lang)
        paragraphs = [s.strip() + "." for s in text.rstrip(".").split(". ") if s.strip()]
        if item:
            self.heard.hear([item["id"]])
        self.bus.emit(message.reply("ovos.common_reading.fetch_content.response", {"paragraphs": paragraphs}))

    def handle_read_ping(self, message: Message):
        self.bus.emit(message.reply("ovos.common_reading.pong", {"skill_id": self.skill_id, "collection": "Emkay"}))

    def handle_read_vocabulary(self, message: Message = None):
        """The words for "the announcements from Emkay" in each language. Not "the news":
        the reading pipeline leaves the news to news skills."""
        asked = {str(l).lower().split("-")[0] for l in ((message.data.get("langs") if message else None) or [])}
        for lang in self.read_langs():
            if asked and lang.split("-")[0].lower() not in asked:
                continue
            data = {"skill_id": self.skill_id, "lang": lang.split("-")[0].lower(),
                    "content_types": {"announcement": self.voc_list("news_kind", lang) or []},
                    "collections": self.voc_list("news_collection", lang) or []}
            self.bus.emit(message.reply("ovos.common_reading.vocabulary", data) if message
                          else Message("ovos.common_reading.vocabulary", data))

    def shutdown(self):
        """The reading pipeline stops asking us."""
        self.bus.emit(Message("ovos.common_reading.vocabulary", {"skill_id": self.skill_id, "remove": True}))
        super().shutdown()
