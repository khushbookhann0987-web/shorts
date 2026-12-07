"""Caption rendering. Captions are drawn with Pillow as transparent PNG frames (rounded box,
colors, border, font, animation) and then overlaid by FFmpeg, so every style option is visible."""
import os
import re
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

CW, CH = 1080, 560
FPS = 30
OVERLAY_Y = 1920 - CH - 240

FONT_FILES = {
    "Arial": ["arialbd.ttf", "Arial Bold.ttf", "LiberationSans-Bold.ttf"],
    "Impact": ["impact.ttf"],
    "Verdana": ["verdanab.ttf", "Verdana Bold.ttf", "DejaVuSans-Bold.ttf"],
    "Segoe UI": ["segoeuib.ttf"],
    "Georgia": ["georgiab.ttf", "Georgia Bold.ttf"],
    "Courier New": ["courbd.ttf", "Courier New Bold.ttf"],
    "DejaVu Sans": ["DejaVuSans-Bold.ttf"],
}
FONT_DIRS = [r"C:\Windows\Fonts", "/usr/share/fonts", "/usr/local/share/fonts",
             "/Library/Fonts", "/System/Library/Fonts", str(Path.home() / ".fonts")]
_index = None


def _font_index():
    global _index
    if _index is None:
        _index = {}
        for d in FONT_DIRS:
            if os.path.isdir(d):
                for root, _, files in os.walk(d):
                    for f in files:
                        if f.lower().endswith((".ttf", ".otf")):
                            _index.setdefault(f.lower(), os.path.join(root, f))
    return _index


def load_font(family, size):
    idx = _font_index()
    for name in FONT_FILES.get(family, [family + ".ttf"]) + ["arialbd.ttf", "dejavusans-bold.ttf", "liberationsans-bold.ttf"]:
        p = idx.get(name.lower())
        if p:
            try:
                return ImageFont.truetype(p, size)
            except OSError:
                continue
    return ImageFont.load_default(size)


def hex_rgba(h, alpha=1.0):
    h = h.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return (r, g, b, int(255 * max(0, min(1, alpha))))


def word_timings(script, duration):
    """Estimate per-word timing by weighting word length and punctuation pauses."""
    words = script.split()
    weights = []
    for w in words:
        wt = len(re.sub(r"\W", "", w)) + 1.5
        if re.search(r"[.!?]$", w):
            wt += 4
        elif re.search(r"[,;:]$", w):
            wt += 2
        weights.append(wt)
    total, usable, t, out = sum(weights), max(0.5, duration - 0.1), 0.0, []
    for w, wt in zip(words, weights):
        d = usable * wt / total
        out.append({"w": w, "s": t, "e": t + d})
        t += d
    return out


def chunk_words(timed, max_words=3, max_chars=24):
    chunks, cur = [], []
    for w in timed:
        cur.append(w)
        text = " ".join(x["w"] for x in cur)
        if len(cur) >= max_words or len(text) >= max_chars or re.search(r"[.!?,;:]$", w["w"]):
            chunks.append(cur)
            cur = []
    if cur:
        chunks.append(cur)
    return chunks


def _layout(words, font, probe, max_w):
    lines, cur = [], []
    for w in words:
        if cur and probe.textlength(" ".join(cur + [w]), font=font) > max_w:
            lines.append(cur)
            cur = [w]
        else:
            cur.append(w)
    if cur:
        lines.append(cur)
    return lines


def render_box(words, shown, st):
    size = int(st["font_size"])
    font = load_font(st["font_family"], size)
    probe = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    padx, pady, lh = int(size * 0.55), int(size * 0.35), int(size * 1.3)
    lines = _layout(words, font, probe, CW - 2 * padx - 80)
    bw = int(max(probe.textlength(" ".join(l), font=font) for l in lines)) + 2 * padx
    bh = lh * len(lines) + 2 * pady
    bwid = int(st["border_width"])
    img = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle(
        (0, 0, bw - 1, bh - 1), radius=int(st["corner_radius"]),
        fill=hex_rgba(st["box_color"], int(st["box_opacity"]) / 100),
        outline=hex_rgba(st["border_color"]) if bwid > 0 else None, width=max(bwid, 0),
    )
    stroke = max(2, size // 16) if int(st["box_opacity"]) < 40 else 0
    idx = 0
    for li, line in enumerate(lines):
        x0 = (bw - probe.textlength(" ".join(line), font=font)) / 2
        y = pady + li * lh + int(size * 0.08)
        for j, w in enumerate(line):
            if idx < shown:
                pre = probe.textlength(" ".join(line[:j]) + (" " if j else ""), font=font)
                d.text((x0 + pre, y), w, font=font, fill=st["text_color"], stroke_width=stroke, stroke_fill="#000000")
            idx += 1
    return img


def place(box, scale=1.0, dy=0):
    canvas = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
    if scale != 1.0:
        box = box.resize((max(1, int(box.width * scale)), max(1, int(box.height * scale))), Image.LANCZOS)
    canvas.paste(box, ((CW - box.width) // 2, (CH - box.height) // 2 + dy))
    return canvas


POP = [0.75, 0.88, 1.06, 1.03, 1.0]
SLIDE = [80, 52, 30, 14, 5, 0]


def build_caption_track(script, duration, st, work):
    """Returns path to an FFmpeg concat list of transparent caption frames covering `duration`."""
    work = Path(work)
    work.mkdir(parents=True, exist_ok=True)
    total = int(round(duration * FPS))
    blank = work / "blank.png"
    Image.new("RGBA", (CW, CH), (0, 0, 0, 0)).save(blank)
    events = {0: blank}
    anim = st["animation"]
    for ci, ch in enumerate(chunk_words(word_timings(script, duration))):
        words = [w["w"] for w in ch]
        fs = int(round(ch[0]["s"] * FPS))
        fe = max(fs + 1, int(round(ch[-1]["e"] * FPS)))
        full = render_box(words, len(words), st)

        def save(img, name):
            p = work / f"c{ci}_{name}.png"
            img.save(p)
            return p

        if anim == "typewriter":
            for k, w in enumerate(ch):
                f = max(fs, int(round(w["s"] * FPS)))
                if f < fe:
                    events[f] = save(place(render_box(words, k + 1, st)), f"t{k}")
        elif anim == "pop":
            for i, s in enumerate(POP):
                if fs + i < fe:
                    events[fs + i] = save(place(full, s), f"p{i}")
        elif anim == "slide-up":
            for i, dy in enumerate(SLIDE):
                if fs + i < fe:
                    events[fs + i] = save(place(full, 1.0, dy), f"s{i}")
        else:
            events[fs] = save(place(full), "n")
        events[fe] = blank
    events.setdefault(total, blank)
    frames = sorted(k for k in events if k <= total)
    lines = []
    for a, b in zip(frames, frames[1:]):
        lines.append(f"file '{events[a].as_posix()}'\nduration {(b - a) / FPS:.5f}")
    lines.append(f"file '{events[frames[-1]].as_posix()}'")
    out = work / "captions.txt"
    out.write_text("\n".join(lines), encoding="utf-8")
    return out
