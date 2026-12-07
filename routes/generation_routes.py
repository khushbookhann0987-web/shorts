import shutil

import requests
from flask import Blueprint, jsonify, request

import config
from services import audio_service, pipeline
from utils.video_utils import PipelineError

bp = Blueprint("generation", __name__, url_prefix="/api")


@bp.post("/generate")
def generate():
    topic = (request.get_json(silent=True) or {}).get("topic", "").strip()
    if len(topic) < 3:
        return jsonify(error="Enter a topic of at least 3 characters."), 400
    try:
        return jsonify(job_id=pipeline.start(topic).id)
    except PipelineError as e:
        return jsonify(error=str(e)), 409


@bp.get("/jobs/<job_id>")
def job(job_id):
    j = pipeline.JOBS.get(job_id)
    if not j:
        return jsonify(error="Unknown job."), 404
    return jsonify(j.to_dict(int(request.args.get("since", 0))))


@bp.get("/settings")
def get_settings():
    return jsonify(config.load_settings())


@bp.post("/settings")
def post_settings():
    return jsonify(config.save_settings(request.get_json(silent=True) or {}))


@bp.get("/voices")
def voices():
    engine = request.args.get("engine", "piper")
    try:
        return jsonify(voices=audio_service.list_voices(engine))
    except PipelineError as e:
        return jsonify(voices=[], error=str(e))
    except requests.RequestException as e:
        return jsonify(voices=[], error=f"Could not load voices: {e}")


@bp.get("/health")
def health():
    s = config.load_settings()
    try:
        r = requests.get(s["ollama_url"].rstrip("/") + "/api/tags", timeout=3)
        models = [m["name"] for m in r.json().get("models", [])]
        ollama = {"ok": True, "detail": f"{len(models)} model(s)", "models": models}
    except Exception:
        ollama = {"ok": False, "detail": f"not reachable at {s['ollama_url']}", "models": []}
    piper_ok = bool(audio_service.list_voices("piper"))
    return jsonify(checks={
        "FFmpeg": {"ok": bool(shutil.which("ffmpeg") and shutil.which("ffprobe")), "detail": "on PATH" if shutil.which("ffmpeg") else "not on PATH"},
        "Ollama": ollama,
        "Pixabay key": {"ok": bool(config.env("PIXABAY_API_KEY")), "detail": "set" if config.env("PIXABAY_API_KEY") else "missing in .env"},
        "Piper voice": {"ok": piper_ok, "detail": "found" if piper_ok else "no .onnx voice in voices/"},
    })
