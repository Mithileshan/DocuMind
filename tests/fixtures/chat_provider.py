"""Controlled OpenAI-compatible provider for deployment smoke tests."""
from argparse import ArgumentParser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json


QUOTE = "Full-time employees receive 22 days of vacation per year."


class Handler(BaseHTTPRequestHandler):
    def send_json(self, status, body):
        payload = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        self.send_json(200 if self.path == "/health" else 404, {})

    def do_POST(self):
        if self.path != "/v1/chat/completions":
            self.send_json(404, {})
            return
        request = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        message = request["messages"][-1]["content"]
        if "How many days of vacation" in message and QUOTE in message:
            reply = {"source": 1, "quote": QUOTE}
        else:
            reply = {"source": 0, "quote": ""}
        self.send_json(200, {"choices": [{"message": {"content": json.dumps(reply)}}]})


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8080)
    settings = parser.parse_args()
    ThreadingHTTPServer((settings.host, settings.port), Handler).serve_forever()
