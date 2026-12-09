# checks the eval scoring logic without calling the real model
from langchain_core.messages import AIMessage

from app.agent import build_graph, run_agent
from app.tools import TOOLS
from evals.run_eval import load_cases, run_eval, score_case
from tests.test_graph import FakeLLM


def test_cases_file_is_valid():
    tool_names = {t.name for t in TOOLS}
    cases = load_cases()
    assert len(cases) >= 12
    assert len({c["id"] for c in cases}) == len(cases)
    for c in cases:
        assert set(c["expected_tools"]) <= tool_names, c["id"]


def test_score_ignores_order_and_commas():
    case = {"id": "x", "expected_tools": ["a", "b"], "reply_contains_any": ["31536000"]}
    s = score_case(case, {"tools_called": ["b", "a"], "reply": "A year is max-age=31,536,000."})
    assert s["passed"]


def test_extra_tools_are_fine_but_missing_ones_are_not():
    case = {"id": "x", "expected_tools": ["load"], "reply_contains_any": ["304"]}
    assert score_case(case, {"tools_called": ["load", "search"], "reply": "It's a 304."})["passed"]
    s = score_case(case, {"tools_called": ["search"], "reply": "It's a 200."})
    assert not s["tools_ok"] and not s["reply_ok"]


def test_no_tools_expected_means_none_called():
    case = {"id": "x", "expected_tools": [], "reply_contains_any": []}
    assert not score_case(case, {"tools_called": ["load"], "reply": "hi"})["passed"]


def test_run_eval_end_to_end_with_fake_llm():
    cases = [
        {"id": "s", "question": "Where is sorting mentioned?", "expected_tools": ["search_transcript"], "reply_contains_any": ["0:30"]},
        {"id": "hi", "question": "Hi", "expected_tools": [], "reply_contains_any": []},
    ]
    llm = FakeLLM([
        AIMessage(content="", tool_calls=[{"name": "search_transcript", "args": {"video": "dQw4w9WgXcQ", "query": "sorted"}, "id": "c1"}]),
        AIMessage(content="At [0:30]."),
        AIMessage(content="Hello!"),
    ])
    report = run_eval(build_graph(llm), cases, run_agent)
    assert report["pass_rate"] == 1
