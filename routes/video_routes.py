import json

from flask import Blueprint, jsonify, send_from_directory

import config
from utils.video_utils import clear_dir, dir_size

bp = Blueprint("video", __name__)


@bp.get("/api/shorts")
def shorts():
    items = []
    for f in sorted(config.OUTPUT_DIR.glob("*.mp4"), reverse=True):
        meta = {}
        if f.with_suffix(".json").exists():
            try:
                meta = json.loads(f.with_suffix(".json").read_text(encoding="utf-8"))
            except ValueError:
                pass
        items.append({"filename": f.name, "size": f.stat().st_size, "title": meta.get("title", f.stem), "meta": meta})
    return jsonify(shorts=items)


@bp.get("/media/output/<path:name>")
def serve(name):
    from flask import request
    return send_from_directory(config.OUTPUT_DIR, name, as_attachment=bool(request.args.get("download")), conditional=True)


@bp.get("/api/storage")
def storage():
    cache = sum(dir_size(d) for d in (config.TEMP_DIR, config.DOWNLOADS_DIR, config.AUDIO_DIR))
    return jsonify(cache=cache, shorts=dir_size(config.OUTPUT_DIR))


@bp.post("/api/clear-cache")
def clear_cache():
    freed = sum(clear_dir(d) for d in (config.TEMP_DIR, config.DOWNLOADS_DIR, config.AUDIO_DIR))
    return jsonify(freed=freed)


@bp.post("/api/clear-shorts")
def clear_shorts():
    return jsonify(freed=clear_dir(config.OUTPUT_DIR))
