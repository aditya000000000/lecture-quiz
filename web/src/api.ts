export type ChatResponse = {
  reply: string;
  tools_called: string[];
};

export type Score = { correct: number; total: number };

// the server sends one of these codes when the model can't be used (see app/api.py)
export type ErrorCode = "no_key" | "bad_key" | "no_credit" | "rate_limited" | "offline" | "server_down" | "unknown";

const ERROR_TEXT: Record<ErrorCode, string> = {
  no_key: "The server has no OpenAI key yet.",
  bad_key: "OpenAI didn't accept the key.",
  no_credit: "The OpenAI account is out of credit.",
  rate_limited: "OpenAI is busy. Give it a few seconds and try again.",
  offline: "Couldn't reach OpenAI. Check your internet connection.",
  server_down: "Can't reach the quiz server. Is uvicorn running on port 8000?",
  unknown: "Something went wrong on the server. The uvicorn terminal will have the details.",
};

export class ChatError extends Error {
  code: ErrorCode;
  constructor(code: ErrorCode) {
    super(ERROR_TEXT[code]);
    this.code = code;
  }
}

export async function sendMessage(message: string, threadId: string): Promise<ChatResponse> {
  const res = await fetch("/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ message, thread_id: threadId }),
  });

  if (!res.ok) {
    const body = await res.json().catch(() => null);
    if (body?.error && body.error in ERROR_TEXT) throw new ChatError(body.error);
    // vite answers with an empty 5xx when it can't reach the backend at all
    throw new ChatError(res.status >= 500 && !body ? "server_down" : "unknown");
  }
  return res.json();
}

export async function getScore(videoId: string): Promise<Score | null> {
  try {
    const res = await fetch(`/score/${videoId}`);
    return res.ok ? res.json() : null;
  } catch {
    return null;
  }
}

export type Health = { up: boolean; hasKey: boolean };

export async function getHealth(): Promise<Health> {
  try {
    const res = await fetch("/health");
    if (!res.ok) return { up: false, hasKey: false };
    const body = await res.json();
    return { up: true, hasKey: body.has_key !== false };
  } catch {
    return { up: false, hasKey: false };
  }
}

// same rules as app/transcripts.py, so the page can show the video right away
export function parseVideoId(text: string): string | null {
  const t = text.trim();
  if (t.toLowerCase() === "sample") return "sample";
  const m = t.match(/(?:v=|\/shorts\/|\/embed\/|\/live\/|youtu\.be\/)([A-Za-z0-9_-]{11})/) ?? t.match(/^([A-Za-z0-9_-]{11})$/);
  return m ? m[1] : null;
}
