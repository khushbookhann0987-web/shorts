from flask import Blueprint, jsonify, request

from services import youtube_service
from utils.video_utils import PipelineError

bp = Blueprint("youtube", __name__, url_prefix="/api/youtube")


@bp.get("/status")
def status():
    return jsonify(youtube_service.status())


@bp.post("/auth")
def auth():
    try:
        youtube_service.authorize()
        return jsonify(ok=True)
    except PipelineError as e:
        return jsonify(error=str(e)), 400


@bp.post("/upload")
def upload():
    d = request.get_json(silent=True) or {}
    try:
        return jsonify(youtube_service.upload(d.get("filename", ""), d.get("privacy", "private"), d.get("schedule") or None))
    except PipelineError as e:
        return jsonify(error=str(e)), 400
