"""Runs the questions in cases.json against the real model and scores them.

python -m evals.run_eval  (needs OPENAI_API_KEY, add --verbose to see replies)

A case passes if the agent called at least the expected tools (it's fine to
also read or search the transcript), and the reply has one of the expected
phrases. If no tools are expected, it must not call any.
"""
import argparse
import json
import sys
from collections import Counter
from pathlib import Path

CASES_PATH = Path(__file__).with_name("cases.json")


def load_cases(path: Path = CASES_PATH) -> list:
    return json.loads(path.read_text())


def score_case(case: dict, result: dict) -> dict:
    called, expected = Counter(result["tools_called"]), Counter(case["expected_tools"])
    tools_ok = not called if not expected else not (expected - called)
    reply = str(result["reply"]).lower().replace(",", "")
    phrases = case.get("reply_contains_any", [])
    reply_ok = not phrases or any(p.lower().replace(",", "") in reply for p in phrases)
    return {"id": case["id"], "tools_ok": tools_ok, "reply_ok": reply_ok, "passed": tools_ok and reply_ok}


def run_eval(graph, cases: list, run_agent) -> dict:
    from app import tools

    scores = []
    for case in cases:
        tools.SCORES.clear()
        # new thread for each case, otherwise memory carries over
        result = run_agent(graph, case["question"], thread_id=f"eval-{case['id']}")
        scores.append({**score_case(case, result), "tools_called": result["tools_called"], "reply": result["reply"]})
    n = len(scores) or 1
    return {
        "cases": scores,
        "tool_accuracy": sum(s["tools_ok"] for s in scores) / n,
        "reply_accuracy": sum(s["reply_ok"] for s in scores) / n,
        "pass_rate": sum(s["passed"] for s in scores) / n,
    }


def main() -> int:
    from app.agent import build_graph, build_llm, run_agent

    parser = argparse.ArgumentParser()
    parser.add_argument("--verbose", action="store_true", help="print every reply")
    args = parser.parse_args()

    report = run_eval(build_graph(build_llm()), load_cases(), run_agent)
    for s in report["cases"]:
        mark = "PASS" if s["passed"] else "FAIL"
        print(f"{mark}  {s['id']:<24} tools={s['tools_called']}")
        if args.verbose or not s["passed"]:
            print(f"      reply: {s['reply']!r}")
    print(
        f"\nTool selection accuracy: {report['tool_accuracy']:.0%}"
        f"   Reply check: {report['reply_accuracy']:.0%}"
        f"   Overall pass rate: {report['pass_rate']:.0%}  ({len(report['cases'])} cases)"
    )
    return 0 if report["pass_rate"] == 1 else 1


if __name__ == "__main__":
    sys.exit(main())
