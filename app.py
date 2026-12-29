from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
import yt_dlp
import httpx
import re

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

PIPED_INSTANCES = [
    "https://pipedapi.kavin.rocks",
    "https://api.piped.private.coffee",
    "https://pipedapi.adminforge.de",
    "https://pipedapi.drgns.space",
]

def extract_yt_id(url: str):
    m = re.search(r"(?:v=|youtu\.be/|shorts/|embed/)([A-Za-z0-9_-]{11})", url)
    return m.group(1) if m else None

async def youtube_piped_fallback(video_id: str, is_audio: bool):
    async with httpx.AsyncClient(timeout=12.0, follow_redirects=True) as client:
        for base in PIPED_INSTANCES:
            try:
                r = await client.get(f"{base}/streams/{video_id}")
                if r.status_code != 200:
                    continue
                data = r.json()
                title = data.get("title", "fiction-youtube")
                if is_audio:
                    streams = data.get("audioStreams") or []
                    if streams:
                        best = sorted(streams, key=lambda x: x.get("bitrate", 0), reverse=True)[0]
                        return best["url"], f"{title}.mp3"
                else:
                    streams = [s for s in (data.get("videoStreams") or []) if not s.get("videoOnly")]
                    if streams:
                        return streams[0]["url"], f"{title}.mp4"
            except Exception:
                continue
    return None, None

@app.get("/")
def home():
    return {"status": "ok", "service": "Fiction Utility API"}

@app.post("/")
async def process_media(request: Request):
    data = await request.json()
    url = (data.get("url") or "").strip()
    is_audio = data.get("isAudioOnly", False) or data.get("downloadMode") == "audio"

    if not url:
        return {"status": "error", "text": "URL is required"}

    yt_id = extract_yt_id(url)

    # 1. Try yt-dlp with non-PO-token clients first
    ydl_opts = {
        "quiet": True,
        "no_warnings": True,
        "nocheckcertificate": True,
        "geo_bypass": True,
        "format": "bestaudio/best" if is_audio else "best[ext=mp4]/best",
        "extractor_args": {
            "youtube": {
                "player_client": ["android_vr", "ios", "web_safari"]
            }
        }
    }

    last_error = ""
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)
            direct_url = info.get("url")
            if not direct_url and "entries" in info:
                direct_url = info["entries"][0].get("url")
            if direct_url:
                title = info.get("title", "fiction-media")
                return {
                    "status": "redirect",
                    "url": direct_url,
                    "filename": f"{title}.{'mp3' if is_audio else 'mp4'}"
                }
    except Exception as e:
        last_error = str(e)

    # 2. Automatic YouTube fallback if Render IP is blocked by YouTube
    if yt_id:
        fb_url, fb_name = await youtube_piped_fallback(yt_id, is_audio)
        if fb_url:
            return {
                "status": "redirect",
                "url": fb_url,
                "filename": fb_name
            }

    return {"status": "error", "text": last_error or "Could not extract media URL."}
    
