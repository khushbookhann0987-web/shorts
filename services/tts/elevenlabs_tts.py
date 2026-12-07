import requests

import config
from utils.video_utils import PipelineError

BASE = "https://api.elevenlabs.io/v1"


def _key():
    k = config.env("ELEVENLABS_API_KEY")
    if not k:
        raise PipelineError("ELEVENLABS_API_KEY is missing in .env.")
    return k


def list_voices():
    r = requests.get(f"{BASE}/voices", headers={"xi-api-key": _key()}, timeout=30)
    if r.status_code == 401:
        raise PipelineError("ElevenLabs rejected the API key.")
    r.raise_for_status()
    return [{"id": v["voice_id"], "name": v["name"]} for v in r.json().get("voices", [])]


def synthesize(text, voice, out_path):
    voice = voice or (list_voices() or [{}])[0].get("id")
    if not voice:
        raise PipelineError("No ElevenLabs voice available on this account.")
    r = requests.post(
        f"{BASE}/text-to-speech/{voice}", params={"output_format": "mp3_44100_128"},
        headers={"xi-api-key": _key()}, json={"text": text, "model_id": "eleven_multilingual_v2"}, timeout=120,
    )
    if r.status_code == 401:
        raise PipelineError("ElevenLabs rejected the API key.")
    if r.status_code != 200:
        raise PipelineError(f"ElevenLabs error {r.status_code}: {r.text[:200]}")
    with open(out_path, "wb") as f:
        f.write(r.content)
    return out_path
