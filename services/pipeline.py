import json
import shutil
import threading
import time
import traceback
import uuid
from datetime import datetime

import config
from services import audio_service, ollama_service, pixabay_service, video_service
from utils.video_utils import PipelineError, check_ffmpeg

JOBS = {}
_lock = threading.Lock()


class Job:
    def __init__(self, topic):
        self.id = uuid.uuid4().hex[:10]
        self.topic = topic
        self.status = "running"
        self.step = "Starting"
        self.progress = 0
        self.logs = []
        self.result = None

    def log(self, level, msg):
        self.logs.append({"t": datetime.now().strftime("%H:%M:%S"), "level": level, "msg": msg})

    def set(self, step, progress):
        self.step, self.progress = step, progress

    def to_dict(self, since=0):
        return {"id": self.id, "status": self.status, "step": self.step, "progress": self.progress,
                "logs": self.logs[since:], "next": len(self.logs), "result": self.result}


def start(topic):
    with _lock:
        if any(j.status == "running" for j in JOBS.values()):
            raise PipelineError("A Short is already being generated. Wait for it to finish.")
        job = Job(topic)
        JOBS[job.id] = job
    threading.Thread(target=_run, args=(job,), daemon=True).start()
    return job


def _run(job):
    work = config.TEMP_DIR / job.id
    work.mkdir(parents=True, exist_ok=True)
    try:
        s = config.load_settings()
        job.log("info", f"Topic: {job.topic}")
        job.set("Checking tools", 3)
        check_ffmpeg()
        key = config.env("PIXABAY_API_KEY")
        if not key:
            raise PipelineError("PIXABAY_API_KEY is missing. Add it to .env and restart the app.")

        job.set("Writing script", 10)
        content = ollama_service.generate_content(job.topic, s, job.log)
        job.log("ok", f"Title: {content['title']}")
        job.log("info", f"Script ({len(content['script'].split())} words): {content['script']}")

        job.set("Recording voiceover", 30)
        audio, duration = audio_service.make_voiceover(content["script"], s, work, job.log)
        if duration > 60:
            job.log("warn", "Voiceover is over 60s; it may not qualify as a Short on every platform.")

        job.set("Finding stock clips", 45)
        n = video_service.clip_count(duration)
        clips = pixabay_service.fetch_clips(content["keywords"], job.topic, n, key, config.DOWNLOADS_DIR, job.log)

        job.set("Editing video", 65)
        visual = video_service.compose(clips, duration, s, work, job.log)

        job.set("Adding captions", 85)
        name = f"short_{datetime.now().strftime('%Y%m%d_%H%M%S')}.mp4"
        out = config.OUTPUT_DIR / name
        video_service.finalize(visual, audio, content["script"], duration, s, work, out, job.log)

        meta = {**content, "topic": job.topic, "duration": round(duration, 1), "filename": name}
        out.with_suffix(".json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
        job.result = meta
        job.set("Done", 100)
        job.log("ok", f"Finished: {name} ({duration:.1f}s)")
        job.status = "done"
    except PipelineError as e:
        job.log("error", str(e))
        job.status = "error"
    except Exception as e:  # noqa
        job.log("error", f"Unexpected error: {e}")
        job.log("error", traceback.format_exc()[-800:])
        job.status = "error"
    finally:
        shutil.rmtree(work, ignore_errors=True)
