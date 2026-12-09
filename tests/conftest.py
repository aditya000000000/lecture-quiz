import pytest

from app import tools, transcripts

FAKE_VIDEO = [
    {"start": 0.0, "text": "Welcome, today is about binary search."},
    {"start": 30.0, "text": "Binary search only works on a sorted list."},
    {"start": 75.0, "text": "Each step cuts the search space in half, so it is O(log n)."},
    {"start": 190.0, "text": "A common bug is an off by one error in the loop condition."},
]


@pytest.fixture(autouse=True)
def no_network_and_clean_state(monkeypatch):
    """Every test starts with empty caches, and 'YouTube' only knows one video."""

    def fake_fetch(video_id):
        if video_id == "dQw4w9WgXcQ":
            return list(FAKE_VIDEO)
        raise RuntimeError("no captions")

    monkeypatch.setattr(transcripts, "fetcher", fake_fetch)
    transcripts.TRANSCRIPTS.clear()
    tools.SCORES.clear()
