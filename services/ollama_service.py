import json
import re

import requests

from utils.video_utils import PipelineError

PROMPT = """You write scripts for YouTube Shorts.
Topic: {topic}

Return ONLY a JSON object with these keys:
"script": spoken narration, 85 to 110 words, strong hook in the first sentence, plain sentences, no emojis, no hashtags, no stage directions.
"title": catchy title, at most 70 characters.
"description": 2 to 3 sentences followed by relevant hashtags including #Shorts.
"tags": array of 8 to 12 short tags.
"keywords": array of 6 concrete English search terms (1 to 3 words each) for stock footage, in scene order, describing things that can be filmed."""


def _clean_script(text):
    text = re.sub(r"\[.*?\]|\*+|#\w+", "", text)
    return re.sub(r"\s+", " ", text).strip()


def generate_content(topic, settings, log):
    base = settings["ollama_url"].rstrip("/")
    model = settings["ollama_model"]
    log("info", f"Asking Ollama ({model}) to write the script...")
    for attempt in (1, 2):
        try:
            r = requests.post(
                f"{base}/api/generate",
                json={"model": model, "prompt": PROMPT.format(topic=topic), "stream": False,
                      "format": "json", "think": False,
                      "options": {"temperature": 0.8, "num_predict": 700}},
                timeout=300,
            )
        except requests.ConnectionError:
            raise PipelineError(f"Ollama is not reachable at {base}. Start it with `ollama serve` and check the URL in Settings.")
        except requests.Timeout:
            raise PipelineError("Ollama timed out. The model may still be loading; try again.")
        if r.status_code == 404:
            raise PipelineError(f"Ollama model '{model}' is not installed. Run: ollama pull {model}")
        if r.status_code != 200:
            raise PipelineError(f"Ollama returned HTTP {r.status_code}: {r.text[:200]}")
        try:
            raw = r.json().get("response", "")
            match = re.search(r"\{.*\}", raw, re.S)
            if not match:
                log("warn", f"Model reply had no JSON. Start of reply: {raw[:150]!r}")
                raise ValueError("no json")
            data = json.loads(match.group(0))
            data = {str(k).lower(): v for k, v in data.items()}
            script = _clean_script(str(data["script"]))
            if len(script.split()) < 40:
                log("warn", f"Script too short ({len(script.split())} words).")
                raise ValueError("script too short")
            tags = [str(t).strip().lstrip("#") for t in data.get("tags", []) if str(t).strip()][:15]
            keywords = [str(k).strip()[:60] for k in data.get("keywords", []) if str(k).strip()]
            return {
                "script": script,
                "title": str(data.get("title") or topic)[:100],
                "description": str(data.get("description") or ""),
                "tags": tags,
                "keywords": keywords or topic.split()[:4],
            }
        except (ValueError, KeyError, TypeError):
                        log("warn", f"Unusable reply (attempt {attempt}/2): {r.json().get('response', '')[:300]!r}")
    raise PipelineError("Ollama did not return a valid script after 2 attempts. Try a larger model or rephrase the topic.")