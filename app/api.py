"""FastAPI wrapper: POST /chat to talk to the agent."""
import openai
from fastapi import FastAPI
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from app.agent import build_graph, build_llm, has_api_key, run_agent
from app.tools import get_score

app = FastAPI(title="Lecture Quiz Agent")
_graph = None


def get_graph():
    global _graph
    if _graph is None:
        _graph = build_graph(build_llm())
    return _graph


class ChatRequest(BaseModel):
    message: str
    thread_id: str = "default"


def model_error(code: str, status: int = 503):
    # the web app picks its message from `code`, so keep these stable
    return JSONResponse(status_code=status, content={"error": code})


@app.post("/chat")
def chat(req: ChatRequest):
    global _graph
    if not has_api_key():
        return model_error("no_key")
    try:
        return run_agent(get_graph(), req.message, req.thread_id)
    except openai.AuthenticationError:
        _graph = None  # rebuild with the new key once it's fixed
        return model_error("bad_key")
    except openai.RateLimitError as e:
        # OpenAI uses 429 both for "slow down" and for "no credit left"
        return model_error("no_credit" if "quota" in str(e).lower() else "rate_limited", 429)
    except openai.APIConnectionError:
        return model_error("offline")


@app.get("/score/{video}")
def score(video: str):
    # same numbers the agent sees, so the UI can show them without asking the LLM
    return get_score.invoke({"video": video})


@app.get("/health")
def health():
    return {"status": "ok", "has_key": has_api_key()}
