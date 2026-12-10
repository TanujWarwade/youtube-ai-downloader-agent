"""
server.py - Local HTTP API bridge connecting the Chrome Extension on YouTube
to the Playwright + Gemini Browser Automation AI Agent.
"""

import re
import threading
import uuid
from pathlib import Path
from typing import Dict
import uvicorn
import yt_dlp
from starlette.applications import Starlette
from starlette.middleware.cors import CORSMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

from agent import YouTubeDownloadAgent
from config import DOWNLOAD_FOLDER, TARGET_WEBSITE_URL, is_valid_youtube_url, normalize_youtube_url

# In-memory job store: job_id -> {status, logs, saved_file, hitl_event, hitl_msg}
JOBS: Dict[str, dict] = {}


def _download_mp4_hd(job: dict, youtube_url: str, quality: str, log_fn) -> str | None:
    """Download true raw YouTube MP4 quality (e.g. 1080p) using yt-dlp + ffmpeg."""
    height_match = re.search(r"(\d+)", quality)
    max_height = int(height_match.group(1)) if height_match else 1080

    def progress_hook(d: dict) -> None:
        if d.get("status") == "downloading":
            total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
            downloaded = d.get("downloaded_bytes") or 0
            if total > 0:
                pct = min(95, max(10, int((downloaded / total) * 90) + 5))
                job["progress"] = max(job["progress"], pct)
        elif d.get("status") == "finished":
            job["progress"] = max(job["progress"], 96)

    ydl_opts = {
        "format": f"bestvideo[height<={max_height}]+bestaudio/best[height<={max_height}]",
        "merge_output_format": "mp4",
        "outtmpl": str(DOWNLOAD_FOLDER / "%(title)s.%(ext)s"),
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
        "progress_hooks": [progress_hook],
    }

    log_fn(f"[HD Video] Downloading raw YouTube {max_height}p MP4...")
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(youtube_url, download=True)
        filename = ydl.prepare_filename(info)
        mp4_path = str(Path(filename).with_suffix(".mp4"))
        return mp4_path


def _run_agent_job(
    job_id: str,
    youtube_url: str,
    target_website: str,
    media_format: str,
    quality: str,
) -> None:
    job = JOBS[job_id]

    def log_fn(msg: str) -> None:
        job["logs"].append(msg)
        if "Launching Chromium" in msg:
            job["progress"] = max(job["progress"], 15)
        elif "Navigating to" in msg:
            job["progress"] = max(job["progress"], 25)
        elif "Typed text into" in msg:
            job["progress"] = max(job["progress"], 45)
        elif "Clicked element" in msg:
            job["progress"] = max(job["progress"], 65)
        elif "Waited" in msg:
            job["progress"] = min(90, max(job["progress"], job["progress"] + 10))
        elif "[Download] Saved file:" in msg or "[Success] Captured download:" in msg:
            job["progress"] = 100
        print(f"[{job_id[:6]}] {msg}")

    def hitl_fn(msg: str) -> None:
        event = threading.Event()
        job["hitl_event"] = event
        job["hitl_msg"] = msg
        job["status"] = "waiting_human"
        log_fn(f"[HITL PAUSE] {msg}")
        event.wait()
        job["hitl_event"] = None
        job["hitl_msg"] = ""
        job["status"] = "running"

    try:
        if media_format == "mp4":
            saved_path = _download_mp4_hd(job, youtube_url, quality, log_fn)
        else:
            agent = YouTubeDownloadAgent(log_fn=log_fn, hitl_callback=hitl_fn)
            saved_path = agent.run(
                youtube_url,
                target_website=target_website,
                media_format=media_format,
                quality=quality,
            )
        if saved_path:
            job["saved_file"] = saved_path
            job["progress"] = 100
            job["status"] = "completed"
        else:
            job["status"] = "failed"
    except Exception as exc:
        log_fn(f"[Error] {exc}")
        job["status"] = "failed"


async def start_download(request: Request) -> JSONResponse:
    body = await request.json()
    youtube_url = (body.get("url") or "").strip()
    target_website = (body.get("target_website") or TARGET_WEBSITE_URL).strip()
    media_format = (body.get("format") or "mp3").strip().lower()
    quality = (body.get("quality") or ("320kbps" if media_format == "mp3" else "720p")).strip()

    if not is_valid_youtube_url(youtube_url):
        return JSONResponse({"error": "Invalid YouTube URL."}, status_code=400)

    youtube_url = normalize_youtube_url(youtube_url)

    job_id = str(uuid.uuid4())
    JOBS[job_id] = {
        "status": "running",
        "progress": 5,
        "logs": [f"[Server] Started {media_format.upper()} ({quality}) job for {youtube_url}"],
        "saved_file": None,
        "hitl_event": None,
        "hitl_msg": "",
    }

    thread = threading.Thread(
        target=_run_agent_job,
        args=(job_id, youtube_url, target_website, media_format, quality),
        daemon=True,
    )
    thread.start()
    return JSONResponse({"job_id": job_id, "status": "running"})


async def get_status(request: Request) -> JSONResponse:
    job_id = request.path_params["job_id"]
    job = JOBS.get(job_id)
    if not job:
        return JSONResponse({"error": "Job not found"}, status_code=404)

    return JSONResponse({
        "job_id": job_id,
        "status": job["status"],
        "progress": job.get("progress", 0),
        "logs": job["logs"],
        "saved_file": job["saved_file"],
        "hitl_msg": job["hitl_msg"],
    })


async def resume_job(request: Request) -> JSONResponse:
    job_id = request.path_params["job_id"]
    job = JOBS.get(job_id)
    if not job:
        return JSONResponse({"error": "Job not found"}, status_code=404)

    if job.get("hitl_event"):
        job["hitl_event"].set()
        return JSONResponse({"status": "resumed"})
    return JSONResponse({"status": job["status"]})


async def health(request: Request) -> JSONResponse:
    return JSONResponse({"status": "ok"})


app = Starlette(
    routes=[
        Route("/health", health, methods=["GET"]),
        Route("/download", start_download, methods=["POST"]),
        Route("/status/{job_id}", get_status, methods=["GET"]),
        Route("/resume/{job_id}", resume_job, methods=["POST"]),
    ]
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

if __name__ == "__main__":
    print("[Server] YouTube AI Downloader API running on http://127.0.0.1:8765")
    uvicorn.run(app, host="127.0.0.1", port=8765)
