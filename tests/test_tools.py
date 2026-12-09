import pytest

from app.tools import get_score, load_transcript, read_transcript, record_answer, search_transcript
from app.transcripts import parse_video_id, timestamp

VIDEO = "https://www.youtube.com/watch?v=dQw4w9WgXcQ"


@pytest.mark.parametrize(
    "text",
    [
        "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
        "https://youtu.be/dQw4w9WgXcQ?t=42",
        "https://www.youtube.com/shorts/dQw4w9WgXcQ",
        "youtube.com/embed/dQw4w9WgXcQ",
        "dQw4w9WgXcQ",
    ],
)
def test_parse_video_id(text):
    assert parse_video_id(text) == "dQw4w9WgXcQ"


def test_parse_video_id_rejects_junk():
    assert parse_video_id("not a link") is None


def test_timestamp():
    assert timestamp(75) == "1:15"
    assert timestamp(3725) == "1:02:05"


def test_load_gives_outline():
    r = load_transcript.invoke({"video": VIDEO})
    assert r["video_id"] == "dQw4w9WgXcQ"
    assert r["length"] == "3:10"
    # outline line every 2 min: 0:00 and 3:10 (0:30 and 1:15 are too close)
    assert [o[:6] for o in r["outline"]] == ["[0:00]", "[3:10]"]


def test_load_sample_works_offline():
    r = load_transcript.invoke({"video": "sample"})
    assert "caching" in r["title"].lower()
    assert r["words"] > 300


def test_bad_link_and_missing_captions():
    assert "error" in load_transcript.invoke({"video": "hello"})
    assert "error" in load_transcript.invoke({"video": "aaaaaaaaaaa"})


def test_read_range():
    r = read_transcript.invoke({"video": VIDEO, "from_minute": 0.5, "to_minute": 2})
    assert "sorted list" in r["text"] and "O(log n)" in r["text"]
    assert "Welcome" not in r["text"]


def test_read_is_capped_at_ten_minutes():
    from app import transcripts
    transcripts.TRANSCRIPTS["longvideo01"] = [{"start": m * 60.0, "text": f"minute {m}"} for m in range(30)]
    r = read_transcript.invoke({"video": "longvideo01", "from_minute": 0, "to_minute": 30})
    assert "minute 9" in r["text"] and "minute 10" not in r["text"]


def test_search():
    r = search_transcript.invoke({"video": VIDEO, "query": "off by one"})
    assert r["matches"] == ["[3:10] A common bug is an off by one error in the loop condition."]
    assert search_transcript.invoke({"video": VIDEO, "query": "quicksort"})["matches"] == []


def test_score_tracking():
    record_answer.invoke({"video": VIDEO, "correct": True})
    record_answer.invoke({"video": VIDEO, "correct": False})
    assert get_score.invoke({"video": "dQw4w9WgXcQ"}) == {"video_id": "dQw4w9WgXcQ", "correct": 1, "total": 2}
