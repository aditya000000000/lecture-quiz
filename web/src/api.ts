export type ChatResponse = {
  reply: string;
  tools_called: string[];
};

export type Score = { correct: number; total: number };

export async function sendMessage(message: string, threadId: string): Promise<ChatResponse> {
  const res = await fetch("/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ message, thread_id: threadId }),
  });

  if (!res.ok) {
    // a 500 here is almost always a missing or wrong OPENAI_API_KEY on the server
    if (res.status >= 500) {
      throw new Error("The server couldn't reach the model. Check that OPENAI_API_KEY is set where uvicorn is running.");
    }
    throw new Error(`Request failed (${res.status})`);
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

export async function isServerUp(): Promise<boolean> {
  try {
    const res = await fetch("/health");
    return res.ok;
  } catch {
    return false;
  }
}

// same rules as app/transcripts.py, so the page can show the video right away
export function parseVideoId(text: string): string | null {
  const t = text.trim();
  if (t.toLowerCase() === "sample") return "sample";
  const m = t.match(/(?:v=|\/shorts\/|\/embed\/|\/live\/|youtu\.be\/)([A-Za-z0-9_-]{11})/) ?? t.match(/^([A-Za-z0-9_-]{11})$/);
  return m ? m[1] : null;
}
