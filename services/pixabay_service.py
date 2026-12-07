import json
import random

import requests

import config
from utils.video_utils import PipelineError

API = "https://pixabay.com/api/videos/"


def search(query, key, per_page=30):
    try:
        r = requests.get(API, params={"key": key, "q": query[:100], "per_page": per_page, "safesearch": "true"}, timeout=30)
    except requests.RequestException as e:
        raise PipelineError(f"Could not reach Pixabay: {e}")
    if r.status_code in (400, 401, 403):
        raise PipelineError("Pixabay rejected the API key. Check PIXABAY_API_KEY in .env.")
    if r.status_code == 429:
        raise PipelineError("Pixabay rate limit reached. Wait a minute and try again.")
    if r.status_code != 200:
        raise PipelineError(f"Pixabay returned HTTP {r.status_code}.")
    return r.json().get("hits", [])


def _video_url(hit):
    v = hit.get("videos", {})
    for size in ("medium", "large", "small", "tiny"):
        if v.get(size, {}).get("url"):
            return v[size]["url"]
    return None


def _load_used():
    try:
        return json.loads(config.USED_CLIPS_FILE.read_text())
    except (OSError, ValueError):
        return []


def fetch_clips(keywords, topic, n, key, dest, log):
    used = _load_used()
    chosen = []
    terms = [k for k in keywords if k] or [topic]
    for i in range(n):
        term = terms[i % len(terms)]
        hit = None
        for q in dict.fromkeys([term, topic, "abstract background"]):
            pool = [h for h in search(q, key) if _video_url(h) and h["id"] not in [c["id"] for c in chosen]]
            fresh = [h for h in pool if h["id"] not in used]
            pool = fresh or pool
            if pool:
                hit = random.choice(pool[:20])
                log("info", f"Clip {i + 1}/{n}: '{q}' -> Pixabay #{hit['id']}")
                break
            log("warn", f"No clips for '{q}', trying a fallback search.")
        if not hit:
            raise PipelineError("Pixabay returned no usable clips, even for fallback searches. Try a different topic.")
        path = dest / f"{hit['id']}.mp4"
        if not path.exists():
            try:
                with requests.get(_video_url(hit), stream=True, timeout=60) as r:
                    r.raise_for_status()
                    with open(path, "wb") as f:
                        for part in r.iter_content(1 << 16):
                            f.write(part)
            except requests.RequestException as e:
                path.unlink(missing_ok=True)
                raise PipelineError(f"Clip download failed: {e}")
        chosen.append({"id": hit["id"], "path": path, "duration": float(hit.get("duration") or 0)})
    config.USED_CLIPS_FILE.write_text(json.dumps((used + [c["id"] for c in chosen])[-80:]))
    return chosen
