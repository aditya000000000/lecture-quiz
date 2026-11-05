"""Tests the graph wiring with a scripted fake LLM, so no API key is needed."""
from langchain_core.messages import AIMessage

from app.agent import build_graph, run_agent


class FakeLLM:
    """Replays scripted responses and records what it was shown."""

    def __init__(self, script):
        self.script = list(script)
        self.seen = []

    def bind_tools(self, tools):
        return self

    def invoke(self, messages):
        self.seen.append(messages)
        return self.script.pop(0)


def test_agent_calls_tool_then_answers():
    llm = FakeLLM([
        AIMessage(content="", tool_calls=[{"name": "get_policy_status", "args": {"policy_id": "POL-1002"}, "id": "c1"}]),
        AIMessage(content="Policy POL-1002 is lapsed."),
    ])
    out = run_agent(build_graph(llm), "What is the status of POL-1002?")
    assert out["tools_called"] == ["get_policy_status"]
    assert out["reply"] == "Policy POL-1002 is lapsed."
    # the second LLM call must have seen the tool result
    assert any("lapsed" in str(m.content) for m in llm.seen[1])


def test_agent_answers_without_tool():
    llm = FakeLLM([AIMessage(content="Hello! How can I help?")])
    out = run_agent(build_graph(llm), "Hi")
    assert out["tools_called"] == []


def test_memory_is_kept_per_thread():
    llm = FakeLLM([AIMessage(content="one"), AIMessage(content="two")])
    graph = build_graph(llm)
    run_agent(graph, "first message", thread_id="t1")
    run_agent(graph, "second message", thread_id="t1")
    # on the second call the LLM sees system prompt + 3 earlier/new messages
    assert len(llm.seen[1]) == 4
