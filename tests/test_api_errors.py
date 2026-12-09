from fastapi.testclient import TestClient

import app.api as api

client = TestClient(api.app)


def test_chat_without_key_says_so(monkeypatch):
    monkeypatch.setattr(api, "has_api_key", lambda: False)
    res = client.post("/chat", json={"message": "hi"})
    assert res.status_code == 503
    assert res.json() == {"error": "no_key"}


def test_health_reports_key(monkeypatch):
    monkeypatch.setattr(api, "has_api_key", lambda: False)
    assert client.get("/health").json() == {"status": "ok", "has_key": False}


def test_placeholder_key_does_not_count(monkeypatch):
    import dotenv

    from app.agent import has_api_key

    monkeypatch.setattr(dotenv, "load_dotenv", lambda **kw: None)  # ignore the real .env
    monkeypatch.setenv("OPENAI_API_KEY", "your-key-here")
    assert not has_api_key()
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    assert has_api_key()
