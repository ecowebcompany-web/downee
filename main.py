import os
import random
import yt_dlp
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional
import uvicorn

app = FastAPI(
    title="DOWNEE Extractor API",
    description="High-performance media extraction service for social platforms.",
    version="1.0.0"
)

# ── CORS CONFIGURATION ────────────────────────────────────────────────────────
# Necessary for cross-origin requests from mobile/web clients
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── LAYER 1: ADVANCED HEADERS & UA ROTATION ────────────────────────────────────
USER_AGENTS = [
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Mozilla/5.0 (iPhone; CPU iPhone OS 17_2 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.2 Mobile/15E148 Safari/604.1',
]

class FormatInfo(BaseModel):
    url: str
    quality: str
    ext: str
    filesize: Optional[int] = None

class ExtractionResponse(BaseModel):
    status: str = "success"
    title: str
    thumbnail: str
    duration: Optional[int] = None
    url: Optional[str] = None
    ext: Optional[str] = None
    formats: List[FormatInfo]

class ExtractionRequest(BaseModel):
    url: str
    cookies: Optional[str] = None

@app.get("/")
async def health_check():
    return {"status": "online", "service": "DOWNEE Extractor"}

@app.post("/extract", response_model=ExtractionResponse)
async def extract_media(request: ExtractionRequest):
    """
    Extracts direct media URLs from a social media link.
    Crucial: download=False to avoid server storage/bandwidth bloat.
    """
    ua = random.choice(USER_AGENTS)
    
    ydl_opts = {
        'quiet': True,
        'no_warnings': True,
        'format': 'bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best',
        'user_agent': ua,
        'nocheckcertificate': True,
        'extract_flat': False,
        'http_headers': {
            'Accept-Language': 'en-US,en;q=0.9',
            'Referer': 'https://www.google.com/',
        },
    }

    # Platform-specific spoofing
    if "instagram.com" in request.url:
        ydl_opts['http_headers']['Referer'] = 'https://www.instagram.com/'
    elif "tiktok.com" in request.url:
        ydl_opts['format'] = 'bestvideo+bestaudio/best'
        ydl_opts['http_headers']['Referer'] = 'https://www.tiktok.com/'

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            # MAGIC FLAG: download=False (Server only extracts, does not save)
            info = ydl.extract_info(request.url, download=False)
            
            title = info.get('title', 'Unknown Title')
            thumbnail = info.get('thumbnail', '')
            duration = info.get('duration', 0)
            
            formats_list = []
            raw_formats = info.get('formats', [])
            
            # Extract usable direct URLs
            for f in raw_formats:
                url = f.get('url')
                if url and (f.get('vcodec') != 'none' or f.get('acodec') != 'none'):
                    height = f.get('height')
                    label = f"{height}p" if height else f.get('format_note', 'best')
                    formats_list.append(FormatInfo(
                        url=url,
                        quality=label,
                        ext=f.get('ext', 'mp4'),
                        filesize=f.get('filesize') or f.get('filesize_approx')
                    ))
            
            # Fallback for simple direct URL extraction
            if not formats_list and info.get('url'):
                 formats_list.append(FormatInfo(
                    url=info.get('url'),
                    quality='Best',
                    ext=info.get('ext', 'mp4'),
                    filesize=info.get('filesize')
                ))

            if not formats_list:
                raise HTTPException(status_code=404, detail="No downloadable link found.")

            return ExtractionResponse(
                status="success",
                title=title,
                thumbnail=thumbnail,
                duration=duration,
                url=formats_list[0].url if formats_list else "",
                ext=formats_list[0].ext if formats_list else "",
                formats=formats_list
            )

    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Extraction Error: {str(e)}")

if __name__ == "__main__":
    # Render/HeroKu use the PORT environment variable
    port = int(os.environ.get("PORT", 8000))
    uvicorn.run(app, host="0.0.0.0", port=port)
