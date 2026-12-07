import json
from pathlib import Path

import config
from utils.video_utils import PipelineError

SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]
TOKEN = config.BASE / "token.json"


def _secrets():
    p = Path(config.env("YOUTUBE_CLIENT_SECRETS", "client_secret.json"))
    return p if p.is_absolute() else config.BASE / p


def status():
    return {"secrets_found": _secrets().exists(), "authorized": TOKEN.exists()}


def _credentials(interactive=False):
    try:
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
        from google_auth_oauthlib.flow import InstalledAppFlow
    except ImportError:
        raise PipelineError("Google libraries missing. Run: pip install -r requirements.txt")
    creds = Credentials.from_authorized_user_file(str(TOKEN), SCOPES) if TOKEN.exists() else None
    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
    elif not creds or not creds.valid:
        if not interactive:
            raise PipelineError("YouTube is not authorized yet. Click 'Connect YouTube' first.")
        if not _secrets().exists():
            raise PipelineError(f"OAuth client secrets not found at {_secrets()}. Download them from Google Cloud Console.")
        creds = InstalledAppFlow.from_client_secrets_file(str(_secrets()), SCOPES).run_local_server(port=0)
    TOKEN.write_text(creds.to_json())
    return creds


def authorize():
    _credentials(interactive=True)


def upload(filename, privacy, schedule_iso):
    from googleapiclient.discovery import build
    from googleapiclient.errors import HttpError
    from googleapiclient.http import MediaFileUpload

    video = config.OUTPUT_DIR / filename
    if not video.exists():
        raise PipelineError("That Short no longer exists.")
    meta_file = video.with_suffix(".json")
    meta = json.loads(meta_file.read_text(encoding="utf-8")) if meta_file.exists() else {}
    desc = meta.get("description", "")
    if "#shorts" not in desc.lower():
        desc += "\n#Shorts"
    status = {"privacyStatus": privacy if privacy in ("private", "public", "unlisted") else "private",
              "selfDeclaredMadeForKids": False}
    if schedule_iso:
        status["privacyStatus"] = "private"  # YouTube requires private + publishAt for scheduling
        status["publishAt"] = schedule_iso
    body = {"snippet": {"title": meta.get("title", video.stem)[:100], "description": desc,
                        "tags": meta.get("tags", []), "categoryId": "22"}, "status": status}
    yt = build("youtube", "v3", credentials=_credentials())
    try:
        req = yt.videos().insert(part="snippet,status", body=body, media_body=MediaFileUpload(str(video), resumable=True))
        resp = None
        while resp is None:
            _, resp = req.next_chunk()
    except HttpError as e:
        raise PipelineError(f"YouTube upload failed: {e}")
    return {"id": resp["id"], "url": f"https://youtube.com/shorts/{resp['id']}"}
