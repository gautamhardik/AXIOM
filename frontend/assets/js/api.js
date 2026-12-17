// HTTP client: SSE chat stream (fetch + ReadableStream), pins, info.

import { uid } from "./util.js";

const WS_KEY = "axiom.workspace";

export function workspaceId() {
  let id = null;
  try { id = localStorage.getItem(WS_KEY); } catch { /* private mode */ }
  if (!id || !/^[A-Za-z0-9-]{16,64}$/.test(id)) {
    id = uid();
    try { localStorage.setItem(WS_KEY, id); } catch { /* ignore */ }
  }
  return id;
}

const headers = () => ({ "Content-Type": "application/json", "X-Workspace-Id": workspaceId() });

async function json(res) {
  let body = null;
  try { body = await res.json(); } catch { /* empty body */ }
  if (!res.ok) {
    const detail = body && (typeof body.detail === "string" ? body.detail : body.detail?.[0]?.msg);
    const err = new Error(detail || `Request failed (${res.status})`);
    err.status = res.status;
    throw err;
  }
  return body;
}

/**
 * Stream an answer. Calls handlers.stage/result/delta/replace/done/error.
 * Returns when the stream ends. Abort with the given AbortSignal.
 */
export async function streamAnswer(question, conversationId, handlers, signal) {
  let res;
  try {
    res = await fetch("/api/chat/stream", {
      method: "POST",
      headers: headers(),
      body: JSON.stringify({ question, conversation_id: conversationId }),
      signal,
    });
  } catch (e) {
    if (e.name === "AbortError") throw e;
    throw new Error(navigator.onLine === false ? "You are offline. Reconnect and ask again." : "Could not reach the server. Check that it is running, then try again.");
  }
  if (!res.ok) await json(res);
  if (!res.body) throw new Error("The server sent an empty answer. Please try again.");
  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buf = "";
  let ended = false;
  const dispatch = (raw) => {
    let event = "message";
    const data = [];
    for (const line of raw.split("\n")) {
      if (line.startsWith("event:")) event = line.slice(6).trim();
      else if (line.startsWith("data:")) data.push(line.slice(5).trimStart());
    }
    if (!data.length) return;
    let payload;
    try { payload = JSON.parse(data.join("\n")); } catch { return; }
    if (event === "done" || event === "error") ended = true;
    handlers[event]?.(payload);
  };
  try {
    for (;;) {
      const { value, done } = await reader.read();
      if (done) break;
      // Normalise the whole buffer so a CRLF split across two chunks is still recognised.
      buf = (buf + decoder.decode(value, { stream: true })).replace(/\r\n/g, "\n");
      let i;
      while ((i = buf.indexOf("\n\n")) !== -1) {
        dispatch(buf.slice(0, i));
        buf = buf.slice(i + 2);
      }
    }
  } catch (e) {
    reader.cancel().catch(() => {}); // a handler failed or the network dropped: stop the server stream too
    throw e;
  }
  if (buf.trim()) dispatch(buf);
  if (!ended) handlers.error?.({ message: "The connection closed before the answer finished." });
}

export const api = {
  info: () => fetch("/api/info").then(json),
  health: () => fetch("/api/health").then((r) => r.json().then((b) => ({ ok: r.ok, ...b }))),
  pins: () => fetch("/api/pins", { headers: headers() }).then(json),
  pin: (body) => fetch("/api/pins", { method: "POST", headers: headers(), body: JSON.stringify(body) }).then(json),
  refreshPin: (id) => fetch(`/api/pins/${id}/refresh`, { method: "POST", headers: headers() }).then(json),
  deletePin: (id) => fetch(`/api/pins/${id}`, { method: "DELETE", headers: headers() }).then((r) => { if (!r.ok && r.status !== 404) return json(r); }),
  clearPins: () => fetch("/api/pins", { method: "DELETE", headers: headers() }).then((r) => { if (!r.ok) return json(r); }),
};
