from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
import yt_dlp

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/")
def home():
    return {"status": "ok", "service": "Fiction Utility API"}

@app.post("/")
async def process_media(request: Request):
    data = await request.json()
    url = data.get("url")
    is_audio = data.get("isAudioOnly", False) or data.get("downloadMode") == "audio"

    if not url:
        return {"status": "error", "text": "URL is required"}

    ydl_opts = {
        "quiet": True,
        "no_warnings": True,
        "format": "bestaudio/best" if is_audio else "best[ext=mp4]/best",
    }

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)
            direct_url = info.get("url")
            title = info.get("title", "fiction-media")
            return {
                "status": "redirect",
                "url": direct_url,
                "filename": f"{title}.{'mp3' if is_audio else 'mp4'}"
            }
    except Exception as e:
        return {"status": "error", "text": str(e)}
      
