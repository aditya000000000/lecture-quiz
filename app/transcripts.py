"""Getting transcripts and keeping them in memory.

Transcripts come from YouTube through youtube-transcript-api. There's also a
built-in "sample" lecture in data/ so you can try things without YouTube
(and so the tests don't need the internet).
"""
import json
import re
import urllib.request
from pathlib import Path
from typing import Callable, Dict, List, Optional

SAMPLE_PATH = Path(__file__).resolve().parent.parent / "data" / "sample_lecture.json"

# video_id -> list of {"start": seconds, "text": "..."}
TRANSCRIPTS: Dict[str, List[dict]] = {}
TITLES: Dict[str, str] = {}

_ID_PATTERNS = [
    r"(?:v=|/shorts/|/embed/|/live/|youtu\.be/)([A-Za-z0-9_-]{11})",
    r"^([A-Za-z0-9_-]{11})$",
]


def parse_video_id(url_or_id: str) -> Optional[str]:
    text = url_or_id.strip()
    if text.lower() == "sample":
        return "sample"
    for pattern in _ID_PATTERNS:
        m = re.search(pattern, text)
        if m:
            return m.group(1)
    return None


def fetch_from_youtube(video_id: str) -> List[dict]:
    from youtube_transcript_api import YouTubeTranscriptApi

    raw = YouTubeTranscriptApi().fetch(video_id, languages=["en", "en-US", "en-GB", "hi"])
    TITLES[video_id] = fetch_title(video_id)
    return [{"start": s["start"], "text": s["text"]} for s in raw.to_raw_data()]


def fetch_title(video_id: str) -> Optional[str]:
    # YouTube's oEmbed endpoint gives the title without an API key
    url = f"https://www.youtube.com/oembed?format=json&url=https://www.youtube.com/watch?v={video_id}"
    try:
        with urllib.request.urlopen(url, timeout=5) as res:
            return json.loads(res.read())["title"]
    except Exception:
        return None  # not worth failing over


def load_sample() -> List[dict]:
    data = json.loads(SAMPLE_PATH.read_text())
    TITLES["sample"] = data["title"]
    return data["lines"]


# tests swap this out so nothing hits the network
fetcher: Callable[[str], List[dict]] = fetch_from_youtube


def get_lines(video_id: str) -> List[dict]:
    """Return the transcript, fetching it the first time."""
    if video_id not in TRANSCRIPTS:
        TRANSCRIPTS[video_id] = load_sample() if video_id == "sample" else fetcher(video_id)
    return TRANSCRIPTS[video_id]


def timestamp(seconds: float) -> str:
    seconds = int(seconds)
    h, rest = divmod(seconds, 3600)
    m, s = divmod(rest, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"
