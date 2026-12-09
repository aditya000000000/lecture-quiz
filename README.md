# Lecture Quiz

I watch a lot of lectures on YouTube and forget most of them a week later. So I built an agent that reads a lecture's transcript and quizzes me on it, one question at a time, and points me back to the exact moment in the video when I get something wrong.

It's a LangGraph tool-calling agent behind a FastAPI endpoint, with a small React page that shows the video next to the chat. Timestamps in the agent's replies are clickable and jump the video to that point.

## How it works

```mermaid
flowchart LR
    S([START]) --> A[agent: LLM decides]
    A -- tool call --> T[tools: run it]
    T --> A
    A -- reply --> E([END])
```

The main problem is that a 1 hour lecture is around 10k words, and I didn't want to paste the whole thing into every prompt. So the agent works with the transcript in pieces through tools:

| Tool | What it does |
| --- | --- |
| `load_transcript` | Fetches the captions and returns the length plus a rough outline (one line every 2 minutes) |
| `read_transcript` | Reads a time range, max 10 minutes at a time |
| `search_transcript` | Finds where a word or phrase comes up, with timestamps |
| `record_answer` | Records right or wrong after the agent grades an answer |
| `get_score` | Score so far for that lecture |

The prompt tells it to read the part it's asking about before asking, so questions come from what was actually said and not from what the model thinks the lecture probably covered. If you ask about something the lecture doesn't cover, it's supposed to say so.

Where things are:

- `app/transcripts.py`: gets transcripts with `youtube-transcript-api` (no API key needed) and the title from YouTube's oEmbed endpoint. Keeps them in memory after the first fetch.
- `app/tools.py`: the five tools above.
- `app/agent.py`: the graph. `MemorySaver` keeps each chat's history by `thread_id`, so the quiz can go back and forth.
- `app/api.py`: `POST /chat`, plus `GET /score/{video}` for the score box in the UI.
- `data/sample_lecture.json`: a short lecture on HTTP caching that I wrote, so you can try it without YouTube.

## Running it

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # put your OPENAI_API_KEY in here
export $(cat .env | xargs)
uvicorn app.api:app --reload
```

Then the web page, in another terminal:

```bash
cd web
npm install
npm run dev
```

Open http://localhost:5173, paste a lecture link (it needs captions, auto-generated ones are fine) or click the sample lecture. Vite forwards `/chat`, `/score` and `/health` to the API, so there's no CORS setup.

You can also skip the UI:

```bash
curl -X POST localhost:8000/chat -H "Content-Type: application/json" \
  -d '{"message": "Quiz me on https://www.youtube.com/watch?v=aircAruvnKk", "thread_id": "me"}'
```

## Tests

```bash
pytest
```

No API key or internet needed. `tests/conftest.py` swaps the YouTube fetcher for a fake that knows one short "binary search" video. The tool tests cover link parsing (watch, youtu.be, shorts, embed), the outline, reading ranges, search and scores. The graph tests use a fake LLM that replays scripted replies, to check the tool results actually reach the model and memory is kept per thread.

One bug these caught early: because `MemorySaver` keeps the whole conversation, `tools_called` used to list tools from earlier messages too. Now it only counts what happened after the latest user message.

## Evals

Tests only show the wiring works. To check whether the model actually uses the tools well, `evals/cases.json` has 13 questions about the sample lecture, each with the tools it must call and something the answer has to contain (like "304" or "no-store"). There's also one about something the lecture never mentions, to check it doesn't make things up.

```bash
python -m evals.run_eval            # needs OPENAI_API_KEY
python -m evals.run_eval --verbose  # shows every reply
```

It's fine for the agent to call extra tools (reading or searching before answering is good), but it has to call the ones listed. Questions that need no tool fail if it calls one.

## What's missing

- Transcripts, chats and scores are all in memory, so a restart loses them. Scores are per video, not per user.
- Only works for videos with captions. No audio transcription.
- No auth, rate limiting or streaming.
- YouTube sometimes blocks transcript requests from cloud servers, so deploying it would need a proxy.

Things I want to add: spaced repetition (bring back the questions I got wrong a few days later), streaming replies, and storing scores in SQLite.
