import importlib.util
import shutil
import subprocess
import sys
from pathlib import Path

import config
from utils.video_utils import PipelineError


def _voices_dir():
    p = Path(config.env("PIPER_VOICES_DIR", "voices"))
    return p if p.is_absolute() else config.BASE / p


def list_voices():
    voices = [{"id": f.stem, "name": f.stem} for f in sorted(_voices_dir().glob("*.onnx"))]
    single = config.env("PIPER_MODEL")
    if single and Path(single).exists():
        voices.insert(0, {"id": single, "name": Path(single).stem})
    return voices


def _resolve_model(voice):
    if voice and Path(voice).exists():
        return Path(voice)
    if voice and (_voices_dir() / f"{voice}.onnx").exists():
        return _voices_dir() / f"{voice}.onnx"
    voices = list_voices()
    if not voices:
        raise PipelineError("No Piper voice found. Download a .onnx voice (plus its .onnx.json) into the voices/ folder.")
    return _resolve_model(voices[0]["id"])


def _command():
    exe = config.env("PIPER_EXE") or shutil.which("piper")
    if exe:
        return [exe]
    if importlib.util.find_spec("piper"):
        return [sys.executable, "-m", "piper"]
    raise PipelineError("Piper was not found. Install it (`pip install piper-tts`) or set PIPER_EXE in .env.")


def synthesize(text, voice, out_path):
    model = _resolve_model(voice)
    p = subprocess.run(_command() + ["-m", str(model), "-f", str(out_path)], input=text, text=True, capture_output=True)
    if p.returncode != 0 or not Path(out_path).exists():
        raise PipelineError(f"Piper failed: {p.stderr.strip()[-400:]}")
    return out_path
