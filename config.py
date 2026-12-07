import json
import os
from pathlib import Path

from dotenv import load_dotenv

BASE = Path(__file__).parent.resolve()
load_dotenv(BASE / ".env")

MEDIA = BASE / "media"
AUDIO_DIR = MEDIA / "audio"
DOWNLOADS_DIR = MEDIA / "downloads"
OUTPUT_DIR = MEDIA / "output"
TEMP_DIR = MEDIA / "temp"
for _d in (AUDIO_DIR, DOWNLOADS_DIR, OUTPUT_DIR, TEMP_DIR):
    _d.mkdir(parents=True, exist_ok=True)

SETTINGS_FILE = BASE / "settings.json"
USED_CLIPS_FILE = MEDIA / "used_clips.json"

DEFAULT_SETTINGS = {
    "ollama_url": "http://localhost:11434",
    "ollama_model": "llama3.2",
    "tts_engine": "piper",
    "voice": "",
    "caption_theme": "neon",
    "font_family": "Arial",
    "font_size": 64,
    "text_color": "#FFFFFF",
    "box_color": "#0B1226",
    "box_opacity": 80,
    "border_color": "#35E0FF",
    "border_width": 4,
    "corner_radius": 28,
    "animation": "pop",
    "transition": "fade",
    "transition_duration": 0.5,
    "yt_privacy": "private",
    "yt_schedule": "",
}


def env(name, default=""):
    return os.getenv(name, default).strip()


def load_settings():
    data = dict(DEFAULT_SETTINGS)
    if SETTINGS_FILE.exists():
        try:
            data.update(json.loads(SETTINGS_FILE.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            pass
    return data


def save_settings(new):
    data = load_settings()
    for k, default in DEFAULT_SETTINGS.items():
        if k in new:
            v = new[k]
            if isinstance(default, int) and not isinstance(default, bool):
                v = int(float(v))
            elif isinstance(default, float):
                v = float(v)
            data[k] = v
    SETTINGS_FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")
    return data
