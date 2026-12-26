"""Forwards to llama-server and writes one JSON line per chat request."""
import http.server
import json
import sys
import urllib.request

UPSTREAM = "http://127.0.0.1:8080"
LOG = sys.argv[1]


class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def forward(self, body):
        request = urllib.request.Request(UPSTREAM + self.path, data=body, method=self.command)
        request.add_header("Content-Type", "application/json")
        try:
            return urllib.request.urlopen(request, timeout=900)
        except urllib.error.HTTPError as error:
            return error

    def do_GET(self):
        self.reply(self.forward(None).read(), 200, "application/json")

    def reply(self, data, status, kind):
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        upstream = self.forward(body)
        data = upstream.read()
        self.reply(data, upstream.status, upstream.headers.get("Content-Type", "application/json"))
        if not self.path.endswith("/chat/completions"):
            return
        sent = json.loads(body)
        row = {"status": upstream.status, "stream": bool(sent.get("stream")), "max_tokens": sent.get("max_tokens"),
               "last_user": str(sent["messages"][-1].get("content"))[:60],
               "text": 0, "reasoning": 0, "tools": 0, "finish": None, "out": None}
        lines = data.decode("utf-8", "replace").splitlines() if row["stream"] else ["data: " + data.decode()]
        for line in lines:
            if not line.startswith("data: ") or line == "data: [DONE]":
                continue
            event = json.loads(line[6:])
            for choice in event.get("choices", []):
                part = choice.get("delta") or choice.get("message") or {}
                row["text"] += len(part.get("content") or "")
                row["reasoning"] += len(part.get("reasoning_content") or "")
                row["tools"] += len(part.get("tool_calls") or [])
                row["finish"] = choice.get("finish_reason") or row["finish"]
            row["out"] = (event.get("usage") or {}).get("completion_tokens", row["out"])
        with open(LOG, "a") as log:
            log.write(json.dumps(row) + "\n")


http.server.ThreadingHTTPServer(("127.0.0.1", 9090), Handler).serve_forever()
