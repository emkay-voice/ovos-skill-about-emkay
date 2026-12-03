"""Make a video of Emkay telling about himself, to share on the net and in
show and tell: the same scenes and pictures as on a device (scenes.py,
drawing.py), Emkay's own Piper voice, subtitles, his face talking.

    python tools/make_video.py da                    # all three chapters, Danish
    python tools/make_video.py en --chapter privacy  # one chapter
    python tools/make_video.py en --frames 3,40      # a few test stills (seconds)

Writes video/about-emkay-<lang>[-<chapter>].mp4 (1920x1080). Not part of
the installed skill: it takes no room on the device.

What you need: Python 3 with `piper-tts numpy soundfile pillow cairosvg`,
ffmpeg, and the Piper voice for the language in voices/ (<voice>.onnx and
.onnx.json from https://huggingface.co/rhasspy/piper-voices): VOICES below.
The video tells what is true for Emkay by default - hearing, speaking and
thinking on the device - and leaves out the scenes about one device's own
numbers (how often it was online today, how much it keeps), which only a
real device can say.
"""
import argparse
import hashlib
import importlib.util
import re
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
if "ovos_skill_about_emkay" not in sys.modules:
    # only drawing.py and scenes.py are needed: no OVOS to import
    import types
    pkg = types.ModuleType("ovos_skill_about_emkay")
    pkg.__path__ = [str(ROOT)]
    sys.modules["ovos_skill_about_emkay"] = pkg
from ovos_skill_about_emkay import drawing, scenes  # noqa: E402

#: Piper voice per language: Emkay's own (the ones Emkay uses on the device)
VOICES = {"en-US": "en_GB-alan-low", "da-DK": "da_DK-talesyntese-medium", "de-DE": "de_DE-thorsten-medium",
          "nl-NL": "nl_NL-mls-medium", "fr-FR": "fr_FR-siwis-medium", "es-ES": "es_ES-davefx-medium",
          "it-IT": "it_IT-riccardo-x_low", "pt-PT": "pt_PT-tugão-medium", "pt-BR": "pt_BR-faber-medium",
          "ca-ES": "ca_ES-upc_ona-medium"}
LANGS = {"en": "en-US", "da": "da-DK", "de": "de-DE", "nl": "nl-NL", "fr": "fr-FR", "es": "es-ES",
         "it": "it-IT", "pt": "pt-PT", "pt-br": "pt-BR", "ca": "ca-ES", "gl": "gl-ES", "eu": "eu-ES"}
#: words the voice says better spelled another way (only what is spoken; the subtitles keep them)
SPOKEN = {"da-DK": [(r"\bEmkay\b", "Em kæi"), (r"\bHey\b", "Hai"), (r"\bM K\b", "Em kæi"),
                    (r"\bOpenVoiceOS\b", "Open Vojs O S"), (r"\bGitHub\b", "Git hub")],
          "en-US": [(r"\bOpenVoiceOS\b", "Open Voice O S")]}
#: what is true for Emkay as it comes: everything on the device
FACTS = {"thinks": "device", "hears": "device", "speaks": "device"}
NAME, CREATOR, YEAR = "Emkay", "Andreas Lorensen", 2026

W, H, FPS, SR = 1920, 1080, 15, 22050
PICTURE = 860                 # the picture's side, in pixels
GAP, TITLE = 0.9, 2.6         # seconds after a scene, and for a chapter's title
FONT = "/usr/share/fonts/opentype/inter/Inter-{}.otf"


def dialog(lang, name, **fields):
    path = ROOT / "locale" / lang / f"{name}.dialog"
    text = next(l.strip() for l in path.read_text(encoding="utf-8").splitlines() if l.strip())
    for k, v in {"name": NAME, "creator": CREATOR, "year": YEAR, **fields}.items():
        text = text.replace("{" + k + "}", str(v))
    return text


def font(weight, size):
    from PIL import ImageFont
    for path in (FONT.format(weight), "/usr/share/fonts/dejavu-sans-fonts/DejaVuSans.ttf",
                 "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"):
        if Path(path).is_file():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default(size)


# -- voice ------------------------------------------------------------------

def speak(lang, text, cache):
    """The voice saying `text`, sentence by sentence with real pauses (the
    Danish voice leaves too little at full stops); mono float at SR."""
    import soundfile as sf
    voice = ROOT / "voices" / f"{VOICES[lang]}.onnx"
    if not voice.is_file():
        sys.exit(f"missing voice {voice} - see the top of this file")
    for pattern, spoken in SPOKEN.get(lang, []):
        text = re.sub(pattern, spoken, text)
    out = []
    for sentence in [s for s in re.split(r"(?<=[.!?:])\s+", text) if s.strip()]:
        path = cache / (hashlib.md5((voice.name + sentence).encode()).hexdigest()[:16] + ".wav")
        if not path.is_file():
            subprocess.run([sys.executable, "-m", "piper", "-m", str(voice), "--length-scale", "1.08",
                            "-f", str(path)], input=sentence.encode(), check=True, capture_output=True)
        a, sr = sf.read(path)
        a = a.mean(1) if a.ndim > 1 else a
        nz = np.where(np.abs(a) > 0.01)[0]
        if len(nz):
            a = a[max(0, nz[0] - int(0.02 * sr)): nz[-1] + int(0.06 * sr)]
        a = np.interp(np.linspace(0, len(a) - 1, int(len(a) * SR / sr)), np.arange(len(a)), a)
        out += [a, np.zeros(int((0.45 if sentence.endswith(":") else 0.6) * SR))]
    return np.concatenate(out[:-1]) if out else np.zeros(1)


def loudness(audio, t):
    """0..1: how loud the voice is at t, for the mouth."""
    i = int(t * SR)
    chunk = audio[max(0, i - SR // 30): i + SR // 30]
    return float(min(1.0, np.sqrt(np.mean(chunk ** 2)) * 7)) if len(chunk) else 0.0


# -- pictures ---------------------------------------------------------------

def wrap(text, fnt, width, draw):
    lines, line = [], ""
    for word in text.split():
        test = f"{line} {word}".strip()
        if draw.textlength(test, font=fnt) > width and line:
            lines.append(line)
            line = word
        else:
            line = test
    return lines + [line] if line else lines


def render(svg, subtitle=None, title=None):
    import io
    import cairosvg
    from PIL import Image, ImageDraw
    im = Image.new("RGB", (W, H), (0, 0, 0))
    pic = Image.open(io.BytesIO(cairosvg.svg2png(bytestring=svg.encode(), output_width=PICTURE,
                                                 output_height=PICTURE))).convert("RGB")
    im.paste(pic, ((W - PICTURE) // 2, 20 if subtitle else (H - PICTURE) // 2))
    d = ImageDraw.Draw(im)
    if title:
        f = font("Bold", 64)
        d.text((W // 2, H - 130), title, font=f, fill=(245, 245, 245), anchor="mm")
    if subtitle:
        f = font("Medium", 40)
        lines = wrap(subtitle, f, W - 360, d)[-3:]
        y = H - 40 - 52 * len(lines)
        for line in lines:
            d.text((W // 2, y), line, font=f, fill=(232, 237, 245), anchor="ma")
            y += 52
    return im


# -- the film ---------------------------------------------------------------

def plan(lang, chapters):
    """[(kind, visual, text, title)] in order: a title for each chapter, its scenes, and the end."""
    items = []
    for chapter in chapters:
        name = dialog(lang, f"chapter_{chapter}")
        items.append(("title", {"kind": "face"}, None, name[:1].upper() + name[1:]))
        for scene in scenes.told(chapter, FACTS):
            items.append(("scene", scene["visual"], dialog(lang, scene["dialog"]), None))
    if len(chapters) > 1:
        items.append(("scene", {"kind": "face"}, dialog(lang, "told_all"), None))
    return items


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("lang", help="en, da, de, ... or en-US, da-DK, ...")
    ap.add_argument("--chapter", choices=scenes.CHAPTERS)
    ap.add_argument("--frames", help="test stills at these seconds, e.g. 3,40")
    args = ap.parse_args()
    lang = LANGS.get(args.lang.lower(), args.lang)
    if lang not in VOICES:
        sys.exit(f"no voice for {lang} yet: add one to VOICES")
    chapters = [args.chapter] if args.chapter else list(scenes.CHAPTERS)
    out_dir = ROOT / "video"
    cache = out_dir / "cache"
    cache.mkdir(parents=True, exist_ok=True)
    name = f"about-emkay-{lang.split('-')[0]}{'-' + args.chapter if args.chapter else ''}"

    # the sound first: it decides how long every scene lasts
    timeline, sound, t0 = [], [], 0.0
    for kind, visual, text, title in plan(lang, chapters):
        audio = speak(lang, text, cache) if text else np.zeros(int(TITLE * SR))
        length = len(audio) / SR + (GAP if text else 0)
        timeline.append((t0, length, kind, visual, text, title, audio))
        sound += [audio, np.zeros(int(length * SR) - len(audio))]
        t0 += length
    total = t0
    print(f"{name}: {total:.0f} s, {len(timeline)} scenes")

    def still(t):
        for start, length, kind, visual, text, title, audio in timeline:
            if start <= t < start + length:
                local = t - start
                talk = loudness(audio, local) if text and visual["kind"] == "face" else 0.0
                return render(drawing.frame(visual, local, FACTS, talk=talk), text, title)
        return render(drawing.frame({"kind": "face"}, 0), None)

    if args.frames:
        for s in args.frames.split(","):
            path = out_dir / f"{name}-{float(s):.0f}s.png"
            still(float(s)).save(path)
            print(path)
        return

    wav = out_dir / f"{name}.wav"
    pcm = (np.clip(np.concatenate(sound), -1, 1) * 32767).astype("<i2")
    with wave.open(str(wav), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    mp4 = out_dir / f"{name}.mp4"
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i", str(wav),
                           "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p",
                           "-r", "30", "-c:a", "aac", "-b:a", "128k", "-shortest",
                           "-movflags", "+faststart", str(mp4)], stdin=subprocess.PIPE)
    frames = int(total * FPS)
    for i in range(frames):
        ff.stdin.write(still(i / FPS).tobytes())
        if i % (FPS * 20) == 0:
            print(f"  {i / FPS:.0f}/{total:.0f} s", flush=True)
    ff.stdin.close()
    ff.wait()
    wav.unlink()
    print(mp4)


if __name__ == "__main__":
    main()
