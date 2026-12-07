import random

from utils.caption_utils import FPS, OVERLAY_Y, build_caption_track
from utils.video_utils import run_ffmpeg

W, H = 1080, 1920
TRANSITIONS = {"none", "fade", "dissolve", "wipeleft", "wiperight", "slideleft", "slideup", "circleopen", "pixelize", "radial"}


def clip_count(duration):
    return max(2, min(6, round(duration / 7)))


def compose(clips, duration, settings, work, log):
    """Crop every clip to 9:16, then join them so total length equals the voiceover."""
    n = len(clips)
    base = duration / n
    trans = settings["transition"] if settings["transition"] in TRANSITIONS else "fade"
    t = 0.0 if (trans == "none" or n < 2) else min(float(settings["transition_duration"]), base * 0.4)
    segs = []
    for i, c in enumerate(clips):
        length = base + (t if i < n - 1 else 0) + 0.15
        seg = work / f"seg{i}.mp4"
        args = ["-stream_loop", "-1"]
        if c["duration"] > length + 1:
            args += ["-ss", f"{random.uniform(0, c['duration'] - length - 0.5):.2f}"]
        args += ["-i", c["path"], "-t", f"{length:.3f}",
                 "-vf", f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1,fps={FPS},format=yuv420p",
                 "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", seg]
        log("info", f"Cropping clip {i + 1}/{n} to 9:16...")
        run_ffmpeg(args, "clip crop")
        segs.append(seg)

    out = work / "composed.mp4"
    inputs = [x for s in segs for x in ("-i", s)]
    if t == 0:
        filt = "".join(f"[{i}:v]" for i in range(n)) + f"concat=n={n}:v=1:a=0[v]"
        last = "v"
    else:
        parts, prev = [], "0:v"
        for i in range(1, n):
            lab = f"v{i}"
            parts.append(f"[{prev}][{i}:v]xfade=transition={trans}:duration={t:.3f}:offset={i * base:.3f}[{lab}]")
            prev = lab
        filt, last = ";".join(parts), prev
    log("info", f"Joining {n} clips ({'cut' if t == 0 else trans + f' {t:.2f}s'})...")
    run_ffmpeg(inputs + ["-filter_complex", filt, "-map", f"[{last}]", "-t", f"{duration:.3f}",
                         "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", out], "clip join")
    return out


def finalize(visual, audio, script, duration, settings, work, out_path, log):
    log("info", "Rendering captions...")
    track = build_caption_track(script, duration, settings, work / "caps")
    log("info", "Burning captions and muxing audio...")
    run_ffmpeg([
        "-i", visual, "-f", "concat", "-safe", "0", "-i", track, "-i", audio,
        "-filter_complex", f"[1:v]fps={FPS},format=rgba[c];[0:v][c]overlay=0:{OVERLAY_Y}:format=auto,format=yuv420p[v];[2:a]aresample=44100,apad[a]",
        "-map", "[v]", "-map", "[a]", "-t", f"{duration:.3f}",
        "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-c:a", "aac", "-b:a", "160k",
        "-movflags", "+faststart", out_path,
    ], "caption burn")
