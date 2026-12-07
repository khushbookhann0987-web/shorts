import shutil
import subprocess
from pathlib import Path


class PipelineError(Exception):
    """A user-facing error with a clear explanation."""


def check_ffmpeg():
    for tool in ("ffmpeg", "ffprobe"):
        if not shutil.which(tool):
            raise PipelineError(
                f"{tool} was not found on PATH. Install FFmpeg (https://ffmpeg.org/download.html), "
                "add its bin folder to PATH, then restart the app."
            )


def run_ffmpeg(args, label="ffmpeg"):
    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error"] + [str(a) for a in args]
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode != 0:
        raise PipelineError(f"{label} failed: {p.stderr.strip()[-700:]}")


def probe_duration(path):
    p = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(path)],
        capture_output=True, text=True,
    )
    try:
        return float(p.stdout.strip())
    except ValueError:
        raise PipelineError(f"Could not read duration of {path}: {p.stderr.strip()[-300:]}")


def dir_size(path):
    total = 0
    for f in Path(path).rglob("*"):
        if f.is_file() and f.name != ".gitkeep":
            total += f.stat().st_size
    return total


def clear_dir(path, keep_suffix=None):
    freed = 0
    for f in Path(path).iterdir():
        if f.name == ".gitkeep":
            continue
        if f.is_dir():
            freed += dir_size(f)
            shutil.rmtree(f, ignore_errors=True)
        else:
            freed += f.stat().st_size
            f.unlink(missing_ok=True)
    return freed
