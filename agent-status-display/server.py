#!/usr/bin/env python3
"""Agent status light: a tiny LAN server that turns Claude Code hook events
into a red / yellow / green status shown full-screen on an old iPad.

Run on the computer where your agent works:
    python3 server.py            # listens on port 8787
Then open http://<this-computer's-LAN-IP>:8787 in Safari on the iPad.

Endpoints
  GET  /            the display page
  GET  /status      current state as JSON (the page polls this)
  POST /hook        Claude Code hook JSON on the body (see README)
  POST /set?state=working|attention|idle[&label=...]  for any other agent or script
"""
import json
import os
import socket
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

PORT = int(os.environ.get("PORT", "8787"))
HERE = os.path.dirname(os.path.abspath(__file__))
# A "working" session that sends nothing for this long is assumed dead.
STALE_SECONDS = int(os.environ.get("STALE_SECONDS", str(30 * 60)))

lock = threading.Lock()
sessions = {}  # session_id -> {state, project, detail, since, updated}

RANK = {"attention": 2, "working": 1, "idle": 0}


def state_for(event):
    name = event.get("hook_event_name", "")
    if name in ("UserPromptSubmit", "PreToolUse", "PostToolUse", "SubagentStop"):
        return "working"
    if name == "Notification":
        # "idle_prompt" just means Claude has been waiting a while: it is free.
        if event.get("notification_type") == "idle_prompt":
            return "idle"
        return "attention"  # permission prompt or a question for you
    if name in ("Stop", "SessionStart"):
        return "idle"
    if name == "SessionEnd":
        return None  # remove the session
    return None if not name else "keep"


def apply_event(event):
    sid = str(event.get("session_id") or "default")
    new_state = state_for(event)
    now = time.time()
    with lock:
        if new_state is None:
            sessions.pop(sid, None)
            return
        s = sessions.get(sid)
        if s is None:
            s = sessions[sid] = {"state": "idle", "since": now, "detail": ""}
        if new_state != "keep" and new_state != s["state"]:
            s["state"] = new_state
            s["since"] = now
        cwd = event.get("cwd")
        if cwd:
            s["project"] = os.path.basename(cwd.rstrip("/")) or cwd
        if event.get("label"):
            s["project"] = event["label"]
        tool = event.get("tool_name")
        if tool:
            s["detail"] = tool
        elif event.get("hook_event_name") == "UserPromptSubmit":
            s["detail"] = "Thinking"
        elif event.get("message"):
            s["detail"] = event["message"]
        s["updated"] = now


def snapshot():
    now = time.time()
    with lock:
        for s in sessions.values():
            if s["state"] == "working" and now - s["updated"] > STALE_SECONDS:
                s["state"], s["since"], s["detail"] = "idle", now, ""
        active = [dict(s, id=k) for k, s in sessions.items()]
    active.sort(key=lambda s: (-RANK[s["state"]], s["since"]))
    top = active[0] if active else None
    return {
        "state": top["state"] if top else "idle",
        "since": top["since"] if top else None,
        "project": top.get("project", "") if top else "",
        "detail": top.get("detail", "") if top else "",
        "working": sum(1 for s in active if s["state"] == "working"),
        "waiting": sum(1 for s in active if s["state"] == "attention"),
        "sessions": len(active),
        "list": [{"project": a.get("project", "") or "agent", "state": a["state"], "since": a["since"]}
                 for a in active[:8]],
        "now": now,
    }


class Handler(BaseHTTPRequestHandler):
    def _send(self, code, body, ctype="application/json"):
        data = body if isinstance(body, bytes) else body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path = urlparse(self.path).path
        if path in ("/", "/index.html"):
            with open(os.path.join(HERE, "index.html"), "rb") as f:
                self._send(200, f.read(), "text/html; charset=utf-8")
        elif path == "/status":
            self._send(200, json.dumps(snapshot()))
        else:
            self._send(404, '{"error":"not found"}')

    def do_POST(self):
        url = urlparse(self.path)
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b""
        if url.path == "/hook":
            try:
                event = json.loads(raw.decode("utf-8") or "{}")
            except ValueError:
                return self._send(400, '{"error":"bad json"}')
            apply_event(event)
        elif url.path == "/set":
            q = {k: v[0] for k, v in parse_qs(url.query).items()}
            state = q.get("state", "idle")
            if state not in RANK:
                return self._send(400, '{"error":"state must be working, attention or idle"}')
            names = {"working": "PreToolUse", "attention": "Notification", "idle": "Stop"}
            apply_event({
                "session_id": q.get("session", "manual"),
                "hook_event_name": names[state],
                "label": q.get("label", ""),
                "message": q.get("detail", ""),
            })
        else:
            return self._send(404, '{"error":"not found"}')
        self._send(200, '{"ok":true}')

    def log_message(self, fmt, *args):
        if "--verbose" in sys.argv:
            sys.stderr.write("%s\n" % (fmt % args))


def lan_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.255.255.255", 1))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except OSError:
        return "127.0.0.1"


if __name__ == "__main__":
    server = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
    print("Agent status light running.")
    print("  On the iPad, open:  http://%s:%d" % (lan_ip(), PORT))
    print("  Hooks post to:      http://127.0.0.1:%d/hook" % PORT)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
