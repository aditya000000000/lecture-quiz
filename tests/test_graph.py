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
        AIMessage(content="", tool_calls=[{"name": "search_transcript", "args": {"video": "dQw4w9WgXcQ", "query": "sorted"}, "id": "c1"}]),
        AIMessage(content="It says binary search needs a sorted list [0:30]."),
    ])
    out = run_agent(build_graph(llm), "What does it say about sorting?")
    assert out["tools_called"] == ["search_transcript"]
    assert out["reply"].startswith("It says binary search")
    # the second LLM call must have seen the tool result
    assert any("only works on a sorted list" in str(m.content) for m in llm.seen[1])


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


def test_tools_called_only_counts_current_turn():
    llm = FakeLLM([
        AIMessage(content="", tool_calls=[{"name": "load_transcript", "args": {"video": "sample"}, "id": "c1"}]),
        AIMessage(content="Loaded. Ready for a question?"),
        AIMessage(content="Okay, maybe later!"),
    ])
    graph = build_graph(llm)
    first = run_agent(graph, "Load the sample lecture", thread_id="t2")
    second = run_agent(graph, "Not now", thread_id="t2")
    assert first["tools_called"] == ["load_transcript"]
    # used to return ["load_transcript"] here
    assert second["tools_called"] == []


def test_quiz_round_records_score():
    # agent grades an answer and records it, like a real quiz turn
    llm = FakeLLM([
        AIMessage(content="", tool_calls=[{"name": "record_answer", "args": {"video": "sample", "correct": True}, "id": "c1"}]),
        AIMessage(content="Correct! 304 means Not Modified [3:32]."),
    ])
    out = run_agent(build_graph(llm), "It's 304")
    assert out["tools_called"] == ["record_answer"]
    from app.tools import get_score
    assert get_score.invoke({"video": "sample"})["correct"] == 1
