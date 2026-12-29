# Copyright 2026 emkay-voice
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""What Emkay tells about himself: three chapters, each a row of scenes.

A scene is one to three sentences (a dialog in locale/<lang>/, named
<chapter>_<scene>.dialog) and the picture shown while they are said
(drawing.py). Some scenes say what is true on this very device - where it
hears and speaks, how often it was on the internet today - and pick their
dialog from those facts; a scene whose facts are not known is left out.

The skill tells them (__init__.py) and tools/make_video.py makes a video of
them, so the two always tell the same.
"""

#: the chapters, in the order they are offered
CHAPTERS = ("origin", "privacy", "browser")


def _where(facts):
    """The dialog for where Emkay hears, speaks and thinks right now."""
    places = {facts.get("hears"), facts.get("speaks")}
    if "server" in places:
        return "privacy_where_server"
    if "browser" in places:
        return "privacy_where_browser"
    if facts.get("thinks") == "home":
        return "privacy_where_home"
    if facts.get("hears") == "device" and facts.get("speaks") == "device":
        return "privacy_where_device"
    return None


def _today(facts):
    calls = facts.get("calls")
    if calls is None:
        return None
    return "privacy_today_none" if calls == 0 else "privacy_today"


def _local_only(facts):
    return "privacy_local_only" if facts.get("local_only") else None


def _stored(facts):
    if facts.get("stored_mb") is not None and facts.get("skills") is not None:
        return "browser_stored"
    if facts.get("skills") is not None:
        return "browser_stored_skills"
    return None


def _offline(facts):
    """Without the internet he still hears, thinks and answers - unless his
    speech is set to a server (or the browser's own) right now."""
    if {facts.get("hears"), facts.get("speaks")} & {"server", "browser"}:
        return "browser_offline_server"
    return "browser_offline"


def _try(facts):
    """Flight mode: only when it will work."""
    if {facts.get("hears"), facts.get("speaks")} & {"server", "browser"} or facts.get("thinks") == "home":
        return None
    return "browser_try"


#: chapter -> scenes: (scene id, dialog or a function of the facts, picture)
SCENES = {
    "intro": [
        ("intro", "intro", {"kind": "face"}),
    ],
    "origin": [
        ("mycroft", "origin_mycroft", {"kind": "timeline", "year": 2015, "logo": "mycroft.png"}),
        ("mark1", "origin_mark1", {"kind": "timeline", "year": 2016, "photo": "mark1.jpg"}),
        ("mark2", "origin_mark2", {"kind": "timeline", "year": 2018, "photo": "mark2.jpg"}),
        ("mk", "origin_mk", {"kind": "mk"}),
        ("closed", "origin_closed", {"kind": "community", "logo": None}),
        ("ovos", "origin_ovos", {"kind": "community", "logo": "ovos.png", "after": 8}),
        ("emkay", "origin_emkay", {"kind": "timeline", "year": 2026, "drawn": "face"}),
        ("open", "origin_open", {"kind": "github"}),
    ],
    "privacy": [
        ("cloud", "privacy_cloud", {"kind": "houses", "show": "cloud"}),
        ("home", "privacy_home", {"kind": "houses", "show": "home"}),
        ("inside", "privacy_inside", {"kind": "inside"}),
        ("where", _where, {"kind": "where"}),
        ("today", _today, {"kind": "where"}),
        ("local_only", _local_only, {"kind": "where"}),
        ("choice", "privacy_choice", {"kind": "switch"}),
        ("open", "privacy_open", {"kind": "github"}),
        ("ask", "privacy_ask", {"kind": "face"}),
    ],
    "browser": [
        ("myth", "browser_myth", {"kind": "myth"}),
        ("parcel", "browser_parcel", {"kind": "parcel"}),
        ("cookbook", "browser_cookbook", {"kind": "cookbook"}),
        ("stored", _stored, {"kind": "stored"}),
        ("offline", _offline, {"kind": "offline"}),
        ("try", _try, {"kind": "flightmode"}),
    ],
}

#: every dialog a scene can say (the tests check each language has them)
DIALOGS = sorted({d for scenes in SCENES.values() for _, d, _ in scenes if isinstance(d, str)} | {
    "privacy_where_server", "privacy_where_browser", "privacy_where_home", "privacy_where_device",
    "privacy_today", "privacy_today_none", "privacy_local_only", "browser_stored", "browser_stored_skills",
    "browser_offline", "browser_offline_server", "browser_try"})

#: what else the skill says around the chapters
OTHER_DIALOGS = ("chapter_origin", "chapter_privacy", "chapter_browser", "offer_next", "told_all")

#: the fields the scenes' dialogs may fill in
FIELDS = ("name", "creator", "year", "calls", "skills", "mb", "chapter")


def told(chapter: str, facts: dict) -> list:
    """The scenes of a chapter as they are told with these facts:
    [{"id", "dialog", "visual"}], scenes without a dialog left out."""
    out = []
    for scene_id, dialog, visual in SCENES[chapter]:
        if callable(dialog):
            dialog = dialog(facts)
        if dialog:
            out.append({"id": f"{chapter}.{scene_id}", "dialog": dialog, "visual": visual})
    return out
