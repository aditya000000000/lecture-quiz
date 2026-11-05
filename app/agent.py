"""A small LangGraph tool-calling agent.

Graph:  START -> agent -> (tool call?) -> tools -> agent -> ... -> END
The 'agent' node asks the LLM what to do. If the LLM asks for a tool, the
'tools' node runs it and the result goes back to the LLM. When the LLM
answers without a tool call, the graph ends.
"""
import os

from langchain_core.messages import SystemMessage
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode, tools_condition

from app.tools import TOOLS

SYSTEM_PROMPT = (
    "You are an insurance support assistant. Use the tools for policy lookups, "
    "premium estimates and document checklists. Never guess policy data: if a tool "
    "returns an error, tell the user. Keep answers short."
)


def build_llm():
    """Create the real LLM. Needs OPENAI_API_KEY in the environment."""
    from langchain_openai import ChatOpenAI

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
    config = {"configurable": {"thread_id": thread_id}, "recursion_limit": 10}
    result = graph.invoke({"messages": [("user", message)]}, config)
    tools_called = [
        call["name"]
        for m in result["messages"]
        for call in (getattr(m, "tool_calls", None) or [])
    ]
    return {"reply": result["messages"][-1].content, "tools_called": tools_called}
