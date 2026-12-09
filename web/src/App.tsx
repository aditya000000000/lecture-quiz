import { useEffect, useRef, useState } from "react";
import { ChatError, ErrorCode, getHealth, getScore, Health, parseVideoId, Score, sendMessage } from "./api";

type Message = {
  role: "user" | "agent" | "error";
  text: string;
  tools?: string[];
  code?: ErrorCode;
};

// errors you fix once in setup get a card with steps instead of a one-liner
const SETUP_HELP: Partial<Record<ErrorCode, { title: string; steps: string[] }>> = {
  no_key: {
    title: "One more step: add your OpenAI key",
    steps: [
      "Open the .env file in the project folder.",
      "Replace your-key-here with your key from platform.openai.com (it starts with sk-).",
      "Save it and hit Try again. No restart needed.",
    ],
  },
  bad_key: {
    title: "OpenAI didn't accept that key",
    steps: [
      "Check the key in .env was copied in full, with no spaces or quotes.",
      "Make sure it hasn't been revoked at platform.openai.com/api-keys.",
      "Save and hit Try again.",
    ],
  },
  no_credit: {
    title: "The OpenAI account is out of credit",
    steps: ["Add a little credit under Billing at platform.openai.com.", "Then hit Try again. A quiz costs well under a cent."],
  },
};

const toErrorMessage = (err: unknown): Message =>
  err instanceof ChatError
    ? { role: "error", text: err.message, code: err.code }
    : { role: "error", text: "Can't reach the quiz server. Is uvicorn running on port 8000?", code: "server_down" };

const TOOL_LABELS: Record<string, string> = {
  load_transcript: "Loaded transcript",
  read_transcript: "Read a section",
  search_transcript: "Searched transcript",
  record_answer: "Recorded answer",
  get_score: "Checked score",
};

const QUICK_ACTIONS = ["Quiz me", "Give me a harder one", "Summarise the main points", "What's my score?"];

// small inline icons, so nothing depends on emoji or font glyphs
const Icon = ({ d, size = 16 }: { d: string; size?: number }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <path d={d} />
  </svg>
);
const PLAY = "M7 4.5v15l12-7.5z";
const ARROW_UP = "M12 19V5M5 12l7-7 7 7";
const CHECK = "M5 12.5l4.5 4.5L19 7";

const reduceMotion = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;

const newThreadId = () => "web-" + Math.random().toString(36).slice(2, 10);

// pulls "A) ...", "B. ..." lines out of a question so they can be buttons
function splitOptions(text: string) {
  const options: { letter: string; text: string }[] = [];
  const body = text
    .split("\n")
    .filter((line) => {
      const m = line.match(/^\s*(?:[-*]\s*)?\(?([A-D])[).:]\s+(.+)$/);
      if (!m) return true;
      options.push({ letter: m[1], text: m[2].trim() });
      return false;
    })
    .join("\n")
    .trim();
  // a single "A." line is probably just a sentence, not a choice
  return options.length >= 2 ? { body, options } : { body: text, options: [] };
}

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
  const [health, setHealth] = useState<Health | null>(null);
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    getHealth().then(setHealth);
  }, []);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: reduceMotion() ? "auto" : "smooth" });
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
      setMessages((prev) => [...prev, toErrorMessage(err)]);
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
      setMessages((prev) => [...prev, toErrorMessage(err)]);
    } finally {
      setLoading(false);
    }
  }

  function retry(index: number) {
    const lastUser = messages.slice(0, index).map((m) => m.role).lastIndexOf("user");
    if (lastUser < 0) return;
    const text = messages[lastUser].text;
    setMessages((prev) => prev.slice(0, lastUser));
    getHealth().then(setHealth);
    send(text);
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
        <button
          key={i}
          className="stamp"
          onClick={() => setSeekTo(toSeconds(m[1]))}
          aria-label={`Jump to ${m[1]} in the video`}
        >
          <Icon d={PLAY} size={10} />
          {m[1]}
        </button>
      );
    });
  }

  const lastAgent = messages.map((m) => m.role).lastIndexOf("agent");
  const pct = score && score.total > 0 ? Math.round((score.correct / score.total) * 100) : 0;

  return (
    <div className="page">
      <header>
        <button className="brand" onClick={startOver} aria-label="Lecture Quiz, start over">
          <span className="logo" aria-hidden="true">Q</span>
          <span className="brand-name">Lecture Quiz</span>
        </button>
        <div className="header-right">
          <span
            role="status"
            className={"status " + (!health ? "" : !health.up ? "down" : health.hasKey ? "up" : "warn")}
          >
            {!health ? (
              "checking…"
            ) : !health.up ? (
              "offline"
            ) : health.hasKey ? (
              <>
                <span className="hide-narrow">API </span>online
              </>
            ) : (
              "no API key"
            )}
          </span>
          {videoId ? (
            <button className="ghost" onClick={startOver}>
              New lecture
            </button>
          ) : (
            <a className="ghost" href="https://github.com/aditya000000000/lecture-quiz" target="_blank" rel="noreferrer">
              Source
            </a>
          )}
        </div>
      </header>

      {!videoId ? (
        <section className="start">
          <div className="start-copy">
            <h1>
              Did that lecture actually{" "}
              <span className="scribble">
                go in?
                <svg viewBox="0 0 200 20" preserveAspectRatio="none" aria-hidden="true">
                  <path d="M3 13 C 40 6, 80 5, 118 9 S 178 14, 197 6" />
                </svg>
              </span>
            </h1>
            <p className="lede">
              Paste a YouTube link. It reads the captions and asks you questions about what was said, one at a time. When
              you get one wrong it tells you where in the video to look.
            </p>

            <form
              className="link-form"
              onSubmit={(e) => {
                e.preventDefault();
                loadLecture(link);
              }}
            >
              <label htmlFor="link" className="sr-only">
                YouTube lecture link
              </label>
              <input
                id="link"
                type="text"
                inputMode="url"
                autoComplete="off"
                value={link}
                onChange={(e) => setLink(e.target.value)}
                placeholder="youtube.com/watch?v=…"
              />
              <button type="submit" disabled={!link.trim()}>
                Quiz me
              </button>
            </form>
            {health?.up && !health.hasKey && (
              <p className="heads-up">
                Heads up: the server doesn't have an OpenAI key yet, so quizzes won't start. Put it in <code>.env</code>{" "}
                and you're set.
              </p>
            )}
            {messages.map((m, i) => (
              <p key={i} className="form-error" role="alert">
                {m.text}
              </p>
            ))}

            <p className="try-label">Nothing to hand? Try one of these:</p>
            <div className="examples">
              <button className="example" onClick={() => loadLecture("https://www.youtube.com/watch?v=aircAruvnKk")}>
                <img src="https://i.ytimg.com/vi/aircAruvnKk/mqdefault.jpg" alt="" width="96" height="54" />
                <span>
                  <strong>But what is a neural network?</strong>
                  <small>3Blue1Brown · 18 min</small>
                </span>
              </button>
              <button className="example" onClick={() => loadLecture("sample")}>
                <span className="example-thumb" aria-hidden="true">
                  <Icon d={PLAY} />
                </span>
                <span>
                  <strong>HTTP caching explained</strong>
                  <small>Built-in sample · works offline</small>
                </span>
              </button>
            </div>

            <p className="small-print">
              Needs captions (auto-generated is fine). Questions only come from the transcript, so if the lecturer didn't
              say it, it won't ask it.
            </p>
          </div>

          <div className="preview-wrap">
          <figure className="preview" aria-label="What a quiz looks like">
            <figcaption>what a question looks like (sample lecture)</figcaption>
            <p className="preview-q">What does the server send back when your cached copy is still good?</p>
            <ol className="preview-options">
              <li>200 OK with the full file</li>
              <li className="picked">304 Not Modified, no body</li>
              <li>404 Not Found</li>
            </ol>
            <p className="preview-a">
              Right. A 304 just means "use what you've got", so nothing is downloaded again.{" "}
              <span className="stamp">3:32</span>
            </p>
            <div className="preview-score" aria-hidden="true">
              <span className="ring" style={{ ["--pct" as string]: 75 }}>
                <span>75%</span>
              </span>
              3 of 4 right so far
            </div>
          </figure>
          </div>
        </section>
      ) : (
        <div className="workspace">
          <aside>
            {videoId === "sample" ? (
              <div className="video sample">
                <span className="sample-tag">Sample lecture</span>
                <strong>HTTP caching explained</strong>
                <small>7 min · transcript only, no video</small>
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

            <div className="score" role="status">
              <div className="ring" aria-hidden="true" style={{ ["--pct" as string]: pct }}>
                <span>{score && score.total > 0 ? `${pct}%` : "–"}</span>
              </div>
              <div>
                <strong>{score && score.total > 0 ? `${score.correct} of ${score.total} right` : "No answers yet"}</strong>
                <small>{score && score.total > 0 ? "Keep going, it adds up per lecture" : "Hit “Quiz me” to start"}</small>
              </div>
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
            <main aria-live="polite" aria-label="Quiz conversation">
              {messages.map((m, i) => {
                const { body, options } = m.role === "agent" ? splitOptions(m.text) : { body: m.text, options: [] };
                return (
                  <div key={i} className={"msg " + m.role}>
                    {m.role === "agent" && (
                      <span className="avatar" aria-hidden="true">
                        Q
                      </span>
                    )}
                    <div className="msg-body">
                      {m.role === "error" && m.code && SETUP_HELP[m.code] ? (
                        <div className="setup-card" role="alert">
                          <strong>{SETUP_HELP[m.code]!.title}</strong>
                          <ol>
                            {SETUP_HELP[m.code]!.steps.map((step) => (
                              <li key={step}>{step}</li>
                            ))}
                          </ol>
                          <button onClick={() => retry(i)} disabled={loading}>
                            Try again
                          </button>
                        </div>
                      ) : (
                        <div className="bubble" role={m.role === "error" ? "alert" : undefined}>
                          {m.role === "agent" ? renderText(body) : body}
                          {m.role === "error" && i === messages.length - 1 && (
                            <button className="text-link retry" onClick={() => retry(i)} disabled={loading}>
                              Try again
                            </button>
                          )}
                        </div>
                      )}
                      {options.length > 0 && (
                        <div className="options" role="group" aria-label="Answer options">
                          {options.map((o) => (
                            <button
                              key={o.letter}
                              disabled={i !== lastAgent || loading}
                              onClick={() => send(`${o.letter}) ${o.text}`)}
                            >
                              <span className="letter" aria-hidden="true">
                                {o.letter}
                              </span>
                              <span className="sr-only">Option {o.letter}: </span>
                              {o.text}
                            </button>
                          ))}
                        </div>
                      )}
                      {m.tools && m.tools.length > 0 && (
                        <div className="tools">
                          {[...new Set(m.tools)].map((t) => (
                            <span key={t} className="chip" title={t}>
                              <Icon d={CHECK} size={11} />
                              {TOOL_LABELS[t] ?? t}
                            </span>
                          ))}
                        </div>
                      )}
                    </div>
                  </div>
                );
              })}

              {loading && (
                <div className="msg agent">
                  <span className="avatar" aria-hidden="true">
                    Q
                  </span>
                  <div className="bubble typing" role="status" aria-label="Thinking">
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
              <label htmlFor="answer" className="sr-only">
                Your answer or question
              </label>
              <textarea
                id="answer"
                value={input}
                rows={1}
                placeholder="Type your answer, or ask about the lecture…"
                onChange={(e) => setInput(e.target.value)}
                onKeyDown={(e) => {
                  // enter sends, shift+enter adds a new line
                  if (e.key === "Enter" && !e.shiftKey) {
                    e.preventDefault();
                    send(input);
                  }
                }}
              />
              <button type="submit" disabled={loading || !input.trim()} aria-label="Send">
                <Icon d={ARROW_UP} size={18} />
              </button>
            </form>
          </section>
        </div>
      )}
    </div>
  );
}
