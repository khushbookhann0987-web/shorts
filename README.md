# Shorts Forge: topic to finished YouTube Short

Topic → Ollama script/title/description/tags → Piper (or ElevenLabs) voiceover → Pixabay clips → FFmpeg crop, transitions, burned captions → MP4 (9:16, 1080x1920) → optional YouTube upload.

## 1. Install prerequisites
1. **Python 3.10+**
2. **FFmpeg** on PATH (check: `ffmpeg -version` and `ffprobe -version`). Windows: `winget install Gyan.FFmpeg`
3. **Ollama** (https://ollama.com), then pull a model: `ollama pull llama3.2`
4. **Piper voice**: `pip install piper-tts`, then download a voice (the `.onnx` and its `.onnx.json`) into `voices/`, e.g.
   `python -m piper.download_voices en_US-lessac-medium --download-dir voices`
5. **Pixabay API key**: free at https://pixabay.com/api/docs/

## 2. Run (Windows PowerShell)
```powershell
cd youtube_shorts_automation
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env      # then edit .env and paste PIXABAY_API_KEY
ollama serve                # separate window, if not already running
python app.py
```
Open http://127.0.0.1:5000. macOS/Linux: use `source venv/bin/activate` and `cp`.

The log panel's health checks show anything missing (FFmpeg, Ollama, Pixabay key, Piper voice).

## 3. Optional: YouTube upload
1. Google Cloud Console → enable **YouTube Data API v3** → OAuth client ID (type *Desktop app*).
2. Save the JSON as `client_secret.json` in the project root; add your Google account as a test user.
3. In the app click **Connect YouTube**, sign in, then **Upload to YouTube**. Scheduling forces the video private until the publish time. Unverified API projects may be restricted to private uploads by YouTube.

## 4. How the hard requirements are met
- **Duration matches voiceover:** audio length is measured with ffprobe; clip segments are sized to that total (transition overlap included) and output is trimmed to it.
- **2–6 clips:** about one clip per 7 seconds, clamped to 2–6.
- **Variety:** random pick from each search's top results, avoiding the last 80 used clip IDs; random start offset inside each clip.
- **Captions:** drawn with Pillow (rounded box, colors, border, font, animation) as transparent frames and overlaid by FFmpeg. Word timing is estimated from word length and punctuation, so it tracks speech closely but is not forced-aligned.
- **Errors:** missing FFmpeg, Ollama down or model not pulled, bad Pixabay key, no clips, Piper/ElevenLabs failures all produce a plain message in the log and switch the page to the red theme until the next successful action.

## Layout
`app.py`, `config.py`, `routes/` (generation, video, youtube), `services/` (ollama, pixabay, audio, video, pipeline, youtube, tts/), `utils/` (caption, video), `templates/`, `static/`, `media/`.
