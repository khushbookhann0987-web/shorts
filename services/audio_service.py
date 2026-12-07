from services.tts import elevenlabs_tts, piper_tts
from utils.video_utils import PipelineError, probe_duration


def list_voices(engine):
    return (elevenlabs_tts if engine == "elevenlabs" else piper_tts).list_voices()


def make_voiceover(text, settings, work, log):
    engine = settings["tts_engine"]
    log("info", f"Generating voiceover with {engine}...")
    if engine == "elevenlabs":
        out = work / "voice.mp3"
        elevenlabs_tts.synthesize(text, settings["voice"], out)
    elif engine == "piper":
        out = work / "voice.wav"
        piper_tts.synthesize(text, settings["voice"], out)
    else:
        raise PipelineError(f"Unknown TTS engine '{engine}'.")
    duration = probe_duration(out)
    if duration < 5:
        raise PipelineError("Voiceover came out shorter than 5 seconds; the script was probably empty.")
    log("info", f"Voiceover ready: {duration:.1f}s")
    return out, duration
