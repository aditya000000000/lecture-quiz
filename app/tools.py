"""Tools the agent can call.

The agent never sees the whole transcript at once (a 1 hour lecture is
~10k words). It loads an outline first, then reads or searches the parts it
needs to ask or check a question.
"""
from collections import defaultdict

from langchain_core.tools import tool

from app import transcripts as t

# video_id -> {"correct": n, "total": n}
SCORES = defaultdict(lambda: {"correct": 0, "total": 0})

OUTLINE_EVERY_SECONDS = 120
MAX_READ_MINUTES = 10


def _video_or_error(url_or_id: str):
    video_id = t.parse_video_id(url_or_id)
    if video_id is None:
        return None, {"error": f"Couldn't find a YouTube video id in '{url_or_id}'"}
    try:
        return video_id, t.get_lines(video_id)
    except Exception as e:  # no captions, private video, blocked, etc.
        return None, {"error": f"Couldn't get a transcript for {video_id}: {type(e).__name__}"}


@tool
def load_transcript(video: str) -> dict:
    """Load a YouTube lecture's transcript. Pass the link or the video id
    ('sample' loads the built-in demo lecture). Returns the length and a rough
    outline: one line of text every couple of minutes."""
    video_id, lines = _video_or_error(video)
    if video_id is None:
        return lines
    outline, next_mark = [], 0
    for line in lines:
        if line["start"] >= next_mark:
            outline.append(f"[{t.timestamp(line['start'])}] {line['text']}")
            next_mark = line["start"] + OUTLINE_EVERY_SECONDS
    return {
        "video_id": video_id,
        "title": t.TITLES.get(video_id),
        "length": t.timestamp(lines[-1]["start"]) if lines else "0:00",
        "words": sum(len(line["text"].split()) for line in lines),
        "outline": outline,
    }


@tool
def read_transcript(video: str, from_minute: float, to_minute: float) -> dict:
    """Read the transcript between two points, in minutes (max 10 minutes at a time).
    Use this before asking or checking a question about that part."""
    video_id, lines = _video_or_error(video)
    if video_id is None:
        return lines
    to_minute = min(to_minute, from_minute + MAX_READ_MINUTES)
    chunk = [
        f"[{t.timestamp(line['start'])}] {line['text']}"
        for line in lines
        if from_minute * 60 <= line["start"] < to_minute * 60
    ]
    if not chunk:
        return {"error": f"Nothing between minute {from_minute} and {to_minute}"}
    return {"video_id": video_id, "text": "\n".join(chunk)}


@tool
def search_transcript(video: str, query: str) -> dict:
    """Find where a word or phrase comes up in the lecture. Returns matching
    lines with timestamps (up to 8)."""
    video_id, lines = _video_or_error(video)
    if video_id is None:
        return lines
    words = [w for w in query.lower().split() if len(w) > 2] or [query.lower()]
    # lines with every word first, then lines with any of them
    def hits_where(match):
        return [f"[{t.timestamp(l['start'])}] {l['text']}" for l in lines if match(w in l["text"].lower() for w in words)]

    hits = hits_where(all) or hits_where(any)
    if not hits:
        return {"video_id": video_id, "matches": [], "note": f"'{query}' doesn't come up in this lecture"}
    return {"video_id": video_id, "matches": hits[:8], "total_matches": len(hits)}


@tool
def record_answer(video: str, correct: bool) -> dict:
    """Record whether the user got a quiz question right. Call this once after
    every answer you grade."""
    video_id = t.parse_video_id(video) or video
    score = SCORES[video_id]
    score["total"] += 1
    score["correct"] += int(correct)
    return {"video_id": video_id, **score}


@tool
def get_score(video: str) -> dict:
    """Get the user's quiz score so far for this lecture."""
    video_id = t.parse_video_id(video) or video
    return {"video_id": video_id, **SCORES[video_id]}


TOOLS = [load_transcript, read_transcript, search_transcript, record_answer, get_score]
