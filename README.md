# Insurance Support Agent (LangGraph + FastAPI)

A small tool-calling agent built with LangGraph. It answers insurance support questions by calling tools (policy lookup, premium estimate, document checklist) instead of guessing, and is exposed through a FastAPI endpoint.

This is a learning project. The data is mock data, so it runs without any real backend.

## How it works

```mermaid
flowchart LR
    S([START]) --> A[agent node: LLM decides]
    A -- tool call --> T[tools node: run tool]
    T --> A
    A -- final answer --> E([END])
```

- `app/tools.py`: three tools with typed arguments and docstrings the LLM uses to choose them.
- `app/agent.py`: the LangGraph `StateGraph`. The agent node calls the LLM with the tools bound. `tools_condition` routes to the tools node when the LLM requests a tool, and ends otherwise.
- `MemorySaver` keeps conversation history per `thread_id`, so follow-up questions work.
- `recursion_limit` stops the agent from looping forever.
- `app/api.py`: FastAPI `POST /chat` returns the reply and which tools were called.

## Run it

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # add your OPENAI_API_KEY
export $(cat .env | xargs)
uvicorn app.api:app --reload
```

```bash
curl -X POST localhost:8000/chat -H "Content-Type: application/json" \
  -d '{"message": "What is the status of POL-1002?", "thread_id": "demo"}'
```

Example response shape:

```json
{"reply": "...", "tools_called": ["get_policy_status"]}
```

## Tests

```bash
pytest
```

The graph tests use a scripted fake LLM, so they run without an API key. They check that the agent calls a tool, feeds the result back to the LLM, answers without a tool when none is needed, and keeps memory per thread.

## Limitations

- Mock data and in-memory state only (`MemorySaver` is lost on restart).
- No authentication, rate limiting or streaming.
- No automated evaluation of answer quality yet, only wiring tests.

## Next steps

- Replace mock tools with calls to a real REST API.
- Wrap the tools in an MCP server.
- Add an evaluation set of questions with expected tool calls.
- Persist memory with a database checkpointer.
