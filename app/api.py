"""FastAPI wrapper: POST /chat to talk to the agent."""
from fastapi import FastAPI
from pydantic import BaseModel

from app.agent import build_graph, build_llm, run_agent

app = FastAPI(title="Insurance Agent")
_graph = None


def get_graph():
    global _graph
    if _graph is None:
        _graph = build_graph(build_llm())
    return _graph


class ChatRequest(BaseModel):
    message: str
    thread_id: str = "default"


@app.post("/chat")
def chat(req: ChatRequest):
    return run_agent(get_graph(), req.message, req.thread_id)


@app.get("/health")
def health():
    return {"status": "ok"}
