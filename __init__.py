"""About Emkay: who the assistant is and where it comes from.

Emkay's own version of ovos-skill-personal. It answers the same questions,
with the same intents and translations (taken from ovos-skill-personal,
Apache-2.0), but as Emkay.

"Tell me about yourself" is told calmly, in short scenes, with a moving
picture for each (scenes.py, drawing.py), in three chapters you can also
ask for directly:

- where I come from: Mycroft, the Mark 1 and Mark 2 (MK1, MK2), the
  OpenVoiceOS community that carried the work on, and Emkay;
- it's you who decides: privacy, with what is true on this device right now
  (where it hears, speaks and thinks, how often it was on the internet today);
- how can a browser be an assistant: the page comes down once and runs here.

"Next", "back", "again" and "stop" work while he tells; after a chapter he
offers the next one (offer_next in the settings).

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
import base64
import json
import sys
import threading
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

try:
    from ovos_workshop.skills.converse import ConversationalSkill
except ImportError:                                  # older ovos-workshop
    from ovos_workshop.skills import OVOSSkill as ConversationalSkill

try:
    from .drawing import frame
    from .scenes import CHAPTERS, SCENES, told as scenes_told
except ImportError:                                  # pytest imports the repository root as a plain module
    from ovos_skill_about_emkay.drawing import frame
    from ovos_skill_about_emkay.scenes import CHAPTERS, SCENES, told as scenes_told

#: how often a moving picture gets a new frame (seconds)
FRAME_SECONDS = 0.25
#: the pause between two scenes (seconds), unless scene_pause is set
PAUSE = 1.0
#: what is said while he tells, and what it does
COMMANDS = ("next", "back", "again")


#: the skill's own folder: its dialogs and pictures
HERE = Path(__file__).resolve().parent



def emkay_build() -> dict:
    """Which Emkay this is, from the build it runs (EMKAY_BUILD, set by Emkay's worker from build.json):
    version and when it was built (seconds). On another OVOS there is none: {}."""
    import os
    from datetime import datetime
    try:
        raw = json.loads(os.environ.get("EMKAY_BUILD") or "{}")
    except ValueError:
        return {}
    out = {}
    if isinstance(raw.get("version"), str) and raw["version"]:
        out["version"] = raw["version"][:40]
    try:
        out["built"] = int(datetime.fromisoformat(str(raw["built"]).replace("Z", "+00:00")).timestamp())
    except (KeyError, ValueError, TypeError):
        pass
    return out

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
        if name.split("-")[0] == base and (path / "origin_mycroft.dialog").is_file():
            return path
    return folders["en-us"]


def first_line(path: Path) -> str:
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            return line
    return ""


#: the titles of the story's parts on the control panel's page
TITLES = {"mycroft": "Mycroft", "mark1": "Mark 1", "mark2": "Mark 2", "mk": "M K",
          "closed": "2023", "ovos": "OpenVoiceOS", "emkay": "Emkay", "open": "GitHub"}
#: … and their pictures there (tools/pictures.py), where the scene itself draws a moving one
PICTURES = {"mk": "mk.png", "closed": "closed.png", "emkay": "me.png", "open": "open.png"}


def story(lang: str, facts: dict) -> list[dict]:
    """Where I come from, a part per scene with the picture it shows (if
    it has one), for the control panel's page."""
    folder = story_folder(lang)
    parts = []
    for scene_id, dialog, visual in SCENES["origin"]:
        path = folder / f"{dialog}.dialog"
        if not path.is_file():
            path = story_folder("en-us") / f"{dialog}.dialog"
        text = first_line(path)
        for key, value in facts.items():
            text = text.replace("{" + key + "}", str(value))
        part = {"id": scene_id, "title": TITLES[scene_id], "text": text}
        image = visual.get("photo") or visual.get("logo") or PICTURES.get(scene_id)
        if image and (HERE / "gui" / "images" / image).is_file():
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


def where_from_module(module: str) -> str:
    """device, browser or server, from a speech plugin's name (when there is
    no ovos-skill-guardian to ask)."""
    module = (module or "").lower()
    if "browser" in module:
        return "browser"
    if "server" in module or "remote" in module:
        return "server"
    return "device"


def stored_mb():
    """How much this browser keeps for Emkay (models, skills, the page), in
    MB; None outside a browser or when the browser will not say."""
    if sys.platform != "emscripten":
        return None
    try:
        import js
        from pyodide.ffi import run_sync
        estimate = run_sync(js.navigator.storage.estimate())
        return float(estimate.usage) / 1e6
    except Exception:
        return None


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


class AboutEmkaySkill(ConversationalSkill):

    def __init__(self, *args, **kwargs):
        # before OVOSSkill's own setup: OVOS may ask can_converse early
        self._telling = False             # a chapter is being told
        self._command = None              # next, back, again or stop, said while he tells
        self._woken = threading.Event()   # ... cutting the pause between scenes short
        self._film = None                 # the picture on the screen and when it began
        self._film_id = 0
        self._film_lock = threading.Lock()
        self._last_frame = None
        self._gui_shown = False
        self._screen = None               # is there a screen? (asked once a telling)
        self._clock = time.monotonic      # the tests use their own
        super().__init__(*args, **kwargs)

    def initialize(self):
        # the control panel's page (controlpanel.json) asks for the story
        self.add_event("ovos.about-emkay.story", self.handle_page_story, speak_errors=False)
        # ... and which Emkay this is: its version and when it was built
        self.add_event("ovos.about-emkay.version", self.handle_page_version, speak_errors=False)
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

    def handle_page_version(self, message: Message):
        self.bus.emit(message.response(emkay_build()))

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

    def _where(self, dialog):
        """who_am_i and what_am_i tell he lives in your browser. Outside a
        browser (a Mark II, a Pi, the house) he says the _here one, where
        the language has it."""
        if sys.platform != "emscripten" and self._has(f"{dialog}_here"):
            return f"{dialog}_here"
        return dialog

    @intent_handler("who_are_you.intent")
    def handle_who_are_you(self, message: Message):
        self.say(self._where("who_am_i"), "emkay.png")

    @intent_handler("what_are_you.intent")
    def handle_what_are_you(self, message: Message):
        self.say(self._where("what_am_i"), "emkay.png")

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
        """Who I am, and which of the three chapters you want to hear.
        Languages without the chapters (only the questions above are
        translated everywhere) get who_am_i."""
        if not self._has("intro"):
            return self.handle_who_are_you(message)
        facts = self.device_facts(message)
        self._show({"kind": "face"})
        answer = self.get_response("intro", self._data(facts))
        if answer and self.voc_match(answer, "no") and not self._chapter_in(answer):
            return self._end_screen()
        self.tell_chapter(self._chapter_in(answer or "") or "origin", facts)

    @intent_handler("origin.intent")
    def handle_origin(self, message: Message):
        self.tell_chapter("origin", self.device_facts(message))

    @intent_handler("privacy.intent")
    def handle_privacy(self, message: Message):
        self.tell_chapter("privacy", self.device_facts(message))

    @intent_handler("browser.intent")
    def handle_browser(self, message: Message):
        self.tell_chapter("browser", self.device_facts(message))

    # -- telling a chapter ---------------------------------------------------

    def _has(self, dialog):
        return bool(self.dialog_renderer and dialog in self.dialog_renderer.templates)

    def _chapter_in(self, utterance):
        for chapter in CHAPTERS:
            if self.voc_match(utterance, f"chapter_{chapter}"):
                return chapter
        return None

    def _data(self, facts, **more):
        return {**self.facts, **{k: v for k, v in facts.items() if k in ("calls", "skills")},
                "mb": round(facts["stored_mb"]) if facts.get("stored_mb") is not None else "", **more}

    def _setting(self, key, default):
        value = self.settings.get(key)
        return default if value in (None, "") else value

    def tell_chapter(self, chapter: str, facts: dict):
        """Tell `chapter`, scene by scene; then offer the next one not told
        yet (once each), unless offer_next is off."""
        told = set()
        self._telling = True
        try:
            while chapter:
                told.add(chapter)
                if not self._tell_scenes(scenes_told(chapter, facts), facts):
                    return
                left = [c for c in CHAPTERS if c not in told]
                offer = str(self._setting("offer_next", True)).lower() in ("true", "1", "yes", "on")
                if not left or not offer:
                    if not left:
                        self.speak_dialog("told_all", self.facts, wait=True)
                    return
                self._show({"kind": "face"})
                name = self.dialog_renderer.render(f"chapter_{left[0]}", self.facts)
                chapter = left[0] if self.ask_yesno("offer_next", {"chapter": name}) == "yes" else None
        finally:
            self._telling = False
            self._end_screen()
            self._screen = None

    def _tell_scenes(self, rows, facts) -> bool:
        """The scenes, each with its picture, a pause after; "next", "back"
        and "again" move about, "stop" ends. False when stopped."""
        pause = float(self._setting("scene_pause", PAUSE))
        i = 0
        while i < len(rows):
            scene = rows[i]
            self._command = None
            self._woken.clear()
            self._keep_active()
            self._show(scene["visual"], facts)
            self.speak_dialog(scene["dialog"], self._data(facts), wait=True)
            if self._command is None:
                self._woken.wait(pause)
            command = self._command
            if command == "stop":
                return False
            if command == "back":
                i = max(0, i - 1)
            elif command != "again":
                i += 1
        return True

    # what is said while he tells: next, back, again (stop is OVOS' own)

    def _command_in(self, utterance):
        for name in COMMANDS:
            if self.voc_match(utterance, name):
                return name
        return None

    def can_converse(self, message=None):
        if not self._telling or message is None:
            return False
        return any(self._command_in(u) for u in message.data.get("utterances") or [])

    def converse(self, message=None):
        if not self._telling or message is None:
            return False
        for utterance in message.data.get("utterances") or []:
            command = self._command_in(utterance)
            if command:
                self._interrupt(command)
                return True
        return False

    def _interrupt(self, command):
        self._command = command
        self.bus.emit(Message("mycroft.audio.speech.stop"))
        self._woken.set()

    def can_stop(self, message=None):
        return self._telling

    def stop(self):
        if not self._telling:
            return False
        self._interrupt("stop")
        return True

    def _keep_active(self):
        """What is said goes here first (next, back, again) while he tells."""
        activate = getattr(self, "activate", None)
        if activate:
            try:
                activate()
            except Exception:
                pass

    # -- what is true on this device -----------------------------------------

    def device_facts(self, message: Message = None) -> dict:
        """What the privacy and browser chapters tell about this device, as
        far as it is known; what is not known is left out (and so are the
        scenes about it). Asked from a satellite (another session), he
        thinks in the house, and the house's own speech says nothing about
        the device you talk to."""
        facts = {}
        session = ((message.context if message else {}) or {}).get("session") or {}
        if session.get("session_id", "default") != "default":
            facts["thinks"] = "home"
            return facts
        facts["thinks"] = "device"
        status = self._ask("ovos.guardian.status")
        if status:
            for key in ("hears", "speaks"):
                if status.get(key) in ("device", "browser", "server"):
                    facts[key] = status[key]
            facts["local_only"] = status.get("local") == "on"
        else:
            facts["hears"] = where_from_module((self.config_core.get("stt") or {}).get("module", ""))
            facts["speaks"] = where_from_module((self.config_core.get("tts") or {}).get("module", ""))
        network = self._ask("ovos.guardian.network", {"period": "today", "limit": 1})
        if network and network.get("has_log"):
            facts["calls"] = int(network.get("total") or 0)
        skills = self._ask("skillmanager.list", answer="mycroft.skills.list")
        if skills:
            facts["skills"] = len(skills)
        stored = stored_mb()
        if stored is not None:
            facts["stored_mb"] = stored
        return facts

    def _ask(self, msg_type, data=None, answer=None, timeout=1.5):
        try:
            reply = self.bus.wait_for_response(Message(msg_type, data or {}),
                                               answer or f"{msg_type}.response", timeout=timeout)
        except Exception:
            return None
        return reply.data if reply else None

    # -- the moving picture --------------------------------------------------

    def _show(self, visual: dict, facts: dict = None):
        """Show a scene's picture: Emkay's own face (the screen let go, so
        his face talks), or the drawing, a few frames a second."""
        if self._screen is None:
            self._screen = bool(self.gui.connected)   # asked once a telling: it asks the bus
        if not self._screen:
            return
        if visual["kind"] == "face":
            with self._film_lock:
                self._film_id += 1
                self._film = None
            if self._gui_shown:
                self._gui_shown = False
                self._last_frame = None
                self.gui.release()
            return
        with self._film_lock:
            self._film_id += 1
            self._film = {"id": self._film_id, "visual": visual, "facts": facts or {},
                          "start": self._clock()}
        self.gui["title"] = ""
        self.gui["caption"] = ""
        self.gui["fill"] = "PreserveAspectFit"
        self.gui["background_color"] = "#000000"
        self._next_frame(self._film_id)
        if not self._gui_shown:
            self.gui.show_page("SYSTEM_ImageFrame", override_idle=True)
            self._gui_shown = True

    def _next_frame(self, film_id):
        with self._film_lock:
            film = self._film
            if not film or film["id"] != film_id:
                return
            svg = frame(film["visual"], self._clock() - film["start"], film["facts"])
        data = "data:image/svg+xml;base64," + base64.b64encode(svg.encode("utf-8")).decode("ascii")
        if data != self._last_frame:
            self._last_frame = data
            self.gui["image"] = data
        timer = threading.Timer(FRAME_SECONDS, self._next_frame, (film_id,))
        timer.daemon = True
        timer.start()

    def _end_screen(self):
        with self._film_lock:
            self._film_id += 1
            self._film = None
        if self._gui_shown:
            self._gui_shown = False
            self._last_frame = None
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
