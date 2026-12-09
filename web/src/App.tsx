import { useEffect, useRef, useState } from "react";
import { getScore, isServerUp, parseVideoId, Score, sendMessage } from "./api";

type Message = {
  role: "user" | "agent" | "error";
  text: string;
  tools?: string[];
};

const TOOL_LABELS: Record<string, string> = {
  load_transcript: "Loaded transcript",
  read_transcript: "Read a section",
  search_transcript: "Searched transcript",
  record_answer: "Recorded answer",
  get_score: "Checked score",
};

const QUICK_ACTIONS = ["Quiz me", "Give me a harder one", "Summarise the main points", "What's my score?"];

const newThreadId = () => "web-" + Math.random().toString(36).slice(2, 10);

// turns "[3:32]" or "[1:02:05]" into seconds
function toSeconds(stamp: string) {
  return stamp.split(":").reduce((total, part) => total * 60 + Number(part), 0);
}

export default function App() {
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [link, setLink] = useState("");
  const [videoId, setVideoId] = useState<string | null>(null);
  const [seekTo, setSeekTo] = useState(0);
  const [score, setScore] = useState<Score | null>(null);
  const [loading, setLoading] = useState(false);
  const [threadId, setThreadId] = useState(newThreadId);
  const [serverUp, setServerUp] = useState<boolean | null>(null);
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    isServerUp().then(setServerUp);
  }, []);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading]);

  async function send(text: string) {
    const message = text.trim();
    if (!message || loading) return;

    setInput("");
    setMessages((prev) => [...prev, { role: "user", text: message }]);
    setLoading(true);
    try {
      const res = await sendMessage(message, threadId);
      setMessages((prev) => [...prev, { role: "agent", text: res.reply, tools: res.tools_called }]);
      if (videoId) setScore(await getScore(videoId));
    } catch (err) {
      setMessages((prev) => [...prev, { role: "error", text: (err as Error).message }]);
    } finally {
      setLoading(false);
    }
  }

  function loadLecture(raw: string) {
    const id = parseVideoId(raw);
    if (!id) {
      setMessages((prev) => [...prev, { role: "error", text: "That doesn't look like a YouTube link." }]);
      return;
    }
    // each lecture gets its own thread so the agent doesn't mix them up
    const thread = newThreadId();
    setThreadId(thread);
    setVideoId(id);
    setSeekTo(0);
    setScore(null);
    setMessages([]);
    setLink("");
    setTimeout(() => sendLoad(id === "sample" ? "sample" : raw.trim(), thread), 0);
  }

  async function sendLoad(video: string, thread: string) {
    const message = video === "sample" ? "Load the sample lecture and give me a quick overview." : `Load this lecture and give me a quick overview: ${video}`;
    setMessages([{ role: "user", text: message }]);
    setLoading(true);
    try {
      const res = await sendMessage(message, thread);
      setMessages((prev) => [...prev, { role: "agent", text: res.reply, tools: res.tools_called }]);
    } catch (err) {
      setMessages((prev) => [...prev, { role: "error", text: (err as Error).message }]);
    } finally {
      setLoading(false);
    }
  }

  function startOver() {
    setMessages([]);
    setVideoId(null);
    setScore(null);
    setThreadId(newThreadId());
  }

  // make [m:ss] in replies clickable, so you can jump to that part of the video
  function renderText(text: string) {
    return text.split(/(\[\d{1,2}:\d{2}(?::\d{2})?\])/g).map((part, i) => {
      const m = part.match(/^\[([\d:]+)\]$/);
      if (!m) return part;
      if (!videoId || videoId === "sample") return <span key={i} className="stamp">{m[1]}</span>;
      return (
        <button key={i} className="stamp" onClick={() => setSeekTo(toSeconds(m[1]))} title="Jump to this part">
          ▶ {m[1]}
        </button>
      );
    });
  }

  return (
    <div className="page">
      <header>
        <div>
          <h1>Lecture Quiz</h1>
          <p className="sub">Paste a YouTube lecture, then let it quiz you on what was actually said.</p>
        </div>
        <div className="header-right">
          <span className={"status " + (serverUp ? "up" : serverUp === false ? "down" : "")}>
            {serverUp === null ? "checking…" : serverUp ? "API online" : "API offline"}
          </span>
          {videoId && (
            <button className="link" onClick={startOver}>
              New lecture
            </button>
          )}
        </div>
      </header>

      {!videoId ? (
        <section className="start">
          <form
            className="link-form"
            onSubmit={(e) => {
              e.preventDefault();
              loadLecture(link);
            }}
          >
            <input value={link} onChange={(e) => setLink(e.target.value)} placeholder="https://www.youtube.com/watch?v=…" />
            <button type="submit" disabled={!link.trim()}>
              Load
            </button>
          </form>
          <p className="hint">
            Needs a video with captions (most lectures have auto-generated ones). No link handy?{" "}
            <button className="link" onClick={() => loadLecture("sample")}>
              Try the sample lecture on HTTP caching
            </button>
          </p>
          {messages.map((m, i) => (
            <div key={i} className="msg error">
              <div className="bubble">{m.text}</div>
            </div>
          ))}
        </section>
      ) : (
        <div className="workspace">
          <aside>
            {videoId === "sample" ? (
              <div className="video sample">
                <strong>Sample lecture</strong>
                <span>HTTP caching explained · 7 min · transcript only</span>
              </div>
            ) : (
              <iframe
                key={seekTo}
                className="video"
                src={`https://www.youtube-nocookie.com/embed/${videoId}?start=${seekTo}${seekTo ? "&autoplay=1" : ""}`}
                title="Lecture video"
                allow="autoplay; encrypted-media"
                allowFullScreen
              />
            )}
            <div className="score">
              <span>Score</span>
              <strong>{score && score.total > 0 ? `${score.correct} / ${score.total}` : "–"}</strong>
            </div>
            <div className="quick">
              {QUICK_ACTIONS.map((q) => (
                <button key={q} onClick={() => send(q)} disabled={loading}>
                  {q}
                </button>
              ))}
            </div>
          </aside>

          <section className="chat">
            <main>
              {messages.map((m, i) => (
                <div key={i} className={"msg " + m.role}>
                  <div className="bubble">{m.role === "agent" ? renderText(m.text) : m.text}</div>
                  {m.tools && m.tools.length > 0 && (
                    <div className="tools">
                      {[...new Set(m.tools)].map((t) => (
                        <span key={t} className="chip" title={t}>
                          {TOOL_LABELS[t] ?? t}
                        </span>
                      ))}
                    </div>
                  )}
                </div>
              ))}

              {loading && (
                <div className="msg agent">
                  <div className="bubble typing">
                    <span />
                    <span />
                    <span />
                  </div>
                </div>
              )}
              <div ref={bottomRef} />
            </main>

            <form
              className="composer"
              onSubmit={(e) => {
                e.preventDefault();
                send(input);
              }}
            >
              <textarea
                value={input}
                rows={1}
                placeholder="Your answer, or ask about the lecture…"
                onChange={(e) => setInput(e.target.value)}
                onKeyDown={(e) => {
                  // enter sends, shift+enter adds a new line
                  if (e.key === "Enter" && !e.shiftKey) {
                    e.preventDefault();
                    send(input);
                  }
                }}
              />
              <button type="submit" disabled={loading || !input.trim()}>
                Send
              </button>
            </form>
          </section>
        </div>
      )}
    </div>
  );
}
