import os
import tempfile
import yt_dlp


def resolve_video_source(url: str) -> str:
    """Downloads a YouTube video using yt-dlp's automatic best-available stream for OpenCV."""
    if not any(domain in url for domain in ("youtube.com", "youtu.be")):
        return url

    tmp_dir = tempfile.mkdtemp()
    out_template = os.path.join(tmp_dir, "yt_crowd.%(ext)s")

    ydl_opts = {
        # Let yt-dlp choose any available video stream (avoids 'Requested format is not available')
        "format": "bestvideo[height<=720]/best[height<=720]/best",
        "outtmpl": out_template,
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
    }

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=True)
        return ydl.prepare_filename(info)