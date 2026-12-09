"""The LangGraph agent that quizzes you on a lecture.

Graph:  START -> agent -> (tool call?) -> tools -> agent -> ... -> END
The 'agent' node asks the LLM what to do. If the LLM asks for a tool, the
'tools' node runs it and the result goes back to the LLM. When the LLM
answers without a tool call, the graph ends.
"""
import os

from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode, tools_condition

from app.tools import TOOLS

SYSTEM_PROMPT = """You help people learn from YouTube lectures by quizzing them.

- When the user shares a link (or says "sample"), call load_transcript first.
- Only ask about things that are actually in the transcript. Read the part
  you're asking about with read_transcript or search_transcript first.
- Ask one question at a time and wait for the answer. Mix multiple choice
  and short answers. Don't give the answer away in the question.
- When they answer, say if it's right, explain briefly, and point to the
  moment in the lecture as [m:ss]. Then call record_answer.
- If they ask something the lecture doesn't cover, say so instead of guessing.
- Keep replies short. The video id is in the load_transcript result; reuse it."""


def has_api_key() -> bool:
    """True if there's an OpenAI key that isn't the placeholder from .env.example."""
    from dotenv import load_dotenv

    load_dotenv(override=True)
    key = os.getenv("OPENAI_API_KEY", "").strip()
    return bool(key) and key != "your-key-here"


def build_llm():
    """Create the real LLM. Needs OPENAI_API_KEY, either exported or in .env."""
    from dotenv import load_dotenv
    from langchain_openai import ChatOpenAI

    # read .env here rather than at import, so adding or fixing the key later works without a restart
    load_dotenv(override=True)

    return ChatOpenAI(model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"), temperature=0)


def build_graph(llm):
    llm_with_tools = llm.bind_tools(TOOLS)

    def agent_node(state: MessagesState):
        messages = [SystemMessage(content=SYSTEM_PROMPT)] + state["messages"]
        return {"messages": [llm_with_tools.invoke(messages)]}

    graph = StateGraph(MessagesState)
    graph.add_node("agent", agent_node)
    graph.add_node("tools", ToolNode(TOOLS))
    graph.add_edge(START, "agent")
    graph.add_conditional_edges("agent", tools_condition, {"tools": "tools", END: END})
    graph.add_edge("tools", "agent")
    # MemorySaver keeps conversation history per thread_id (in memory only).
    return graph.compile(checkpointer=MemorySaver())


def run_agent(graph, message: str, thread_id: str = "default") -> dict:
    config = {"configurable": {"thread_id": thread_id}, "recursion_limit": 16}
    result = graph.invoke({"messages": [("user", message)]}, config)
    messages = result["messages"]
    # messages has the whole thread (because of MemorySaver), so only look at
    # what came after the latest user message
    last_user = max(i for i, m in enumerate(messages) if isinstance(m, HumanMessage))
    tools_called = [
        call["name"]
        for m in messages[last_user + 1:]
        for call in (getattr(m, "tool_calls", None) or [])
    ]
    return {"reply": messages[-1].content, "tools_called": tools_called}
