# <img src='https://raw.githubusercontent.com/emkay-voice/ovos-skill-about-emkay/main/icon.png' card_color='#22a7f0' width='50' height='50' style='vertical-align:bottom'/> About Emkay

An [OpenVoiceOS](https://openvoiceos.org) skill: who the assistant is and
where it comes from. It answers the questions
[ovos-skill-personal](https://github.com/OpenVoiceOS/ovos-skill-personal)
answers ("who are you", "who made you", "when were you born" …), but as
Emkay – and it tells about itself, calmly, in short scenes with a moving
picture for each.

It is made for [Emkay](https://github.com/emkay-voice/emkay), OpenVoiceOS in
the browser, and takes the place of ovos-skill-personal there.

![Every scene's picture](https://raw.githubusercontent.com/emkay-voice/ovos-skill-about-emkay/main/docs/scenes.png)

## Usage

```
"Who are you?"                 "Hvem er du?"
"Who made you?"                "Hvem har lavet dig?"
"Tell me about yourself"       "Fortæl mig om dig selv"
"Why are you called Emkay?"    "Hvorfor hedder du Emkay?"
"What was Mycroft?"            "Hvad var Mycroft?"
"What is OpenVoiceOS?"         "Hvad er OpenVoiceOS?"
```

"Tell me about yourself" says who it is and asks which of three chapters
you want to hear. Each can also be asked for directly:

```
"Tell me your story"                     "Fortæl mig din historie"
"How do you protect my privacy?"         "Hvordan passer du på mit privatliv?"
"How can you run in a browser?"          "Hvordan kan du køre i en browser?"
```

1. **Where I come from**: a timeline drawing itself year by year – Mycroft
   AI in 2015, the Mark 1 (2016), the Mark 2 with its face (2018), MK1 and
   MK2 becoming M K and then Emkay's eyes, the OpenVoiceOS community carrying
   it on after 2023, and Emkay, everything open on GitHub.
2. **It's you who decides** (privacy): two houses – in one the voice goes out
   to a cloud and a data centre, in the other it all goes round inside the
   house. Then what is true on *this* device right now: where it hears,
   speaks and thinks (on the device, at the house's Emkay Home, or a server
   someone chose), how many times it was on the internet today and whether
   local only is on – asked from
   [ovos-skill-guardian](https://github.com/emkay-voice/ovos-skill-guardian)
   when it is installed. A scene whose facts are not known is left out, so
   it never promises more than is true.
3. **How can a browser be an assistant?**: the browser is a program on the
   device; the page comes down once like a parcel and unpacks into
   OpenVoiceOS, ears, voice and skills; a cookbook delivered once; what is
   kept on the device; and, when its speech is on the device: "put it in
   flight mode and ask me what time it is".

While it tells, "next", "back", "again" and "stop" work. After a chapter it
offers the next one, once (`offer_next`).

The pictures are drawn in code as SVG (`drawing.py`) and sent a few times a
second to the system image page, so they move on every screen. Speech is
the device's own voice, and there are no video or sound files: the four
pictures it has (the Mark 1 photo and three logos) are 28 kB together.

## News from Emkay

```
"What's new in Emkay?"         "Hvad er nyt i Emkay?"
"Read the announcements from Emkay"   "Læs meddelelserne fra Emkay"
```

"What's new in Emkay?" tells what is new in
[Emkay Discussions](https://github.com/orgs/emkay-voice/discussions) in the
groups you follow: first where there is news ("There is something new in
Announcements and Ideas"), then the announcements read aloud, and the
titles of the new threads in the other groups. What you have heard is not
told again. A thread more than a month old is never new, so the first time
you do not hear the whole history.

You follow Announcements until you say otherwise; the other groups are a
checkbox each in the settings (below). With `news_at_start` on, Emkay says
when there is news a minute after it starts, once for each piece of news.

"Read the announcements from Emkay" reads one for the
[common reading pipeline](https://github.com/OpenVoiceOS/ovos-common-reading-pipeline-plugin),
with pause and continue: the newest, or the one whose title you say. It
only answers when Emkay is named. "Read the news" is not one of its
sentences: the reading pipeline leaves the news to news skills.

Reading Discussions needs a GitHub token, so the skill does not: every hour
[emkay-voice.github.io](https://github.com/emkay-voice/emkay-voice.github.io)
writes them to `https://emkay.ai/news.json` (its `tools/news.mjs`), and the
skill reads that, at most every ten minutes. What an announcement says out
loud, in each of Emkay's languages, is written in the post itself, in a
comment GitHub does not show:

```
<!-- emkay
en: Emkay Blocks is here: …
da: Emkay Blocks er her: …
title.da: Emkay Blocks er her
-->
```

A post without one is told by its title; `title.<lang>:` gives the title in a language. What you have heard is kept on the
device, in the skill's own folder (`news_heard.json`), and is sent nowhere.

## Why a skill of its own

ovos-skill-personal's answers come from a few settings (creator, year,
place). Whole chapters with pictures, in every language, are content rather
than settings, and it is Emkay's content, so it belongs in a skill of its
own, as Neon has its own personal skill. The intents and their translations
are ovos-skill-personal's (Apache-2.0, thanks to the OpenVoiceOS community
and its translators), so the same questions work in every language
ovos-skill-personal knows. The chapters and Emkay's own questions are in
every language Emkay ships (English, Danish, German, Dutch, French,
Spanish, Italian, Portuguese, Catalan, Galician and Basque); a language
without them answers "tell me about yourself" with who it is.

Install one or the other: with both, two skills compete for the same
questions. Emkay blacklists ovos-skill-personal for that reason.

## The pictures

While it talks, the screen shows the logo of the organisation it talks
about, the way a news programme does, and a photo of the device:
Mycroft's logo, the Mark 1, the OpenVoiceOS logo and Emkay's own. Where
each comes from and its license: [CREDITS.md](https://github.com/emkay-voice/ovos-skill-about-emkay/blob/main/CREDITS.md). There is no
free picture of the finished Mark 2 yet, so it is drawn: a screen with a
face on a stand.

`python tools/draw.py` draws the sheet of every scene above (`docs/scenes.png`).

## A video to share

The same scenes can become a video, for the net and for show and tell:
Emkay's own Piper voice, subtitles, his face talking, the same pictures.

```bash
python tools/make_video.py da                    # all three chapters, Danish
python tools/make_video.py en --chapter privacy  # one chapter
python tools/make_video.py en --frames 3,40      # a few test stills
```

It needs `piper-tts numpy soundfile pillow cairosvg`, ffmpeg and the Piper
voice in `voices/` (see the top of `tools/make_video.py`), and writes
`video/about-emkay-<lang>.mp4`. The video tells what is true for Emkay as it
comes – everything on the device – and leaves out a device's own numbers. It
is not part of the installed skill.

## In the control panel

Installed where [ovos-control-panel](https://github.com/OpenVoiceOS/ovos-control-panel)
runs, the skill adds an **About Emkay** page to its menu, right after the
panel's own About. It shows the first chapter, where Emkay comes from, in the device's language, with
the same pictures, and the name, maker and year from the settings below.
Then which Emkay this is – its version and when it was built, with a link to the
release notes (only on Emkay, which sets `EMKAY_BUILD`) – who made it, and the
thanks to the projects it stands on, each with its link. Under them are the news
from the groups you follow, new and heard, each with a button that reads it aloud.

It is the page Emkay's ⚙ → *About Emkay* shows on the screen, drawn by
[ovos-gui-web](https://github.com/emkay-voice/ovos-gui-web).

The page is described in `controlpanel.json` (see the panel's
[docs/pages.md](https://github.com/OpenVoiceOS/ovos-control-panel/blob/dev/docs/pages.md)):
the panel draws it, and asks the skill for the story with the message
`ovos.about-emkay.story`, for the version with `ovos.about-emkay.version` and for the news with `ovos.about-emkay.news`
(`ovos.about-emkay.news.read` reads one). Its texts are in `locale/<lang>/controlpanel.json`.
The skill itself needs no web packages. The panel reads its pages when it
starts, so restart it after installing the skill. Pictures in a page need
ovos-control-panel 0.0.1a81 or newer, and the links under the texts a panel with text links
(OpenVoiceOS/ovos-control-panel#213); an older panel shows the texts without them.

## Settings

On the Skills page of the control panel, or in the file below.

## Without the control panel

The settings are in `~/.config/mycroft/skills/ovos-skill-about-emkay.emkay-voice/settings.json`:

| Setting | Default | What it does |
|---|---|---|
| `assistant_name` | `"Emkay"` | What it says it is called |
| `creator` | `"Andreas Lorensen"` | Who it says made it |
| `year_of_birth` | `2026` | When it says it was made |
| `offer_next` | `true` | After a chapter, offer the next one |
| `scene_pause` | `1` | Seconds between the scenes |
| `news_follow_announcements` | `true` | Follow the group *Announcements* in Emkay's discussions |
| `news_follow_general` | `false` | Follow the group *General* in Emkay's discussions |
| `news_follow_ideas` | `false` | Follow the group *Ideas* in Emkay's discussions |
| `news_follow_polls` | `false` | Follow the group *Polls* in Emkay's discussions |
| `news_follow_emkay-help` | `false` | Follow the group *Emkay Help* in Emkay's discussions |
| `news_follow_store-skills` | `false` | Follow the group *Store and Skills* in Emkay's discussions |
| `news_follow_emkay-home-help` | `false` | Follow the group *Emkay Home Help* in Emkay's discussions |
| `news_follow_home-assistant` | `false` | Follow the group *Home Assistant* in Emkay's discussions |
| `news_follow_skill-development` | `false` | Follow the group *Skill Development* in Emkay's discussions |
| `news_follow_plugins-voices` | `false` | Follow the group *Plugins and Voices* in Emkay's discussions |
| `news_follow_translations` | `false` | Follow the group *Translations* in Emkay's discussions |
| `news_follow_show-and-tell` | `false` | Follow the group *Show and tell* in Emkay's discussions |
| `news_at_start` | `false` | Say when there is news, when Emkay starts |

For example, news when Emkay starts, also about the skills:

```json
{
  "news_at_start": true,
  "news_follow_store-skills": true
}
```

OpenVoiceOS makes the file the first time the skill runs: add your lines inside its `{ }` and keep
the rest. Changes work at once, `news_at_start` from the next start.

## License

Apache-2.0. Made by [emkay-voice](https://github.com/emkay-voice), maintained by Andreas Lorensen.

The intents and the translations of ovos-skill-personal's dialogs are from ovos-skill-personal (Apache-2.0).
