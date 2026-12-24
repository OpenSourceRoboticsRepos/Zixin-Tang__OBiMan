"""Run one of the authors' entry points unchanged against a local stub model.

usage: run_entry.py <task_planner*.py> <script.json>   (cwd: a copy of the repo)

The stub speaks the streaming chat API on 127.0.0.1 and returns the hand-written
answers of script.json one by one, repeating the last one. Only the hard-coded
proxy URL is replaced. All requests are saved to requests.json.
"""
import json
import os
import runpy
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlsplit

sys.path.insert(0, os.getcwd())
import llm_api  # noqa: E402  (the authors' module, from the current directory)


def make_handler(answers, requests):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            pass

        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            requests.append({"path": self.path, "body": body})
            text = answers[min(len(requests), len(answers)) - 1]
            base = {"id": "stub", "object": "chat.completion.chunk", "created": 0,
                    "model": body["model"]}
            chunks = [
                {**base, "choices": [{"index": 0, "finish_reason": None,
                                      "delta": {"role": "assistant", "content": text}}]},
                {**base, "choices": [{"index": 0, "finish_reason": "stop", "delta": {}}]},
                {**base, "choices": [], "usage": {"prompt_tokens": 1, "completion_tokens": 1,
                                                  "total_tokens": 2}},
            ]
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()
            for chunk in chunks:
                self.wfile.write(f"data: {json.dumps(chunk)}\n\n".encode())
            self.wfile.write(b"data: [DONE]\n\n")
    return Handler


def main():
    entry, script = sys.argv[1:3]
    with open(script, encoding="utf-8") as f:
        answers = json.load(f)
    requests = []
    server = HTTPServer(("127.0.0.1", 0), make_handler(answers, requests))
    threading.Thread(target=server.serve_forever, daemon=True).start()

    prepare = llm_api.RunningInstruction.prepare_env_for_agent_type

    def prepare_local(self, agent_type):
        prepare(self, agent_type)
        # keep the path of the authors' URL, replace scheme and host
        path = urlsplit(self.base_url).path
        self.base_url = f"http://127.0.0.1:{server.server_port}{path}"

    llm_api.RunningInstruction.prepare_env_for_agent_type = prepare_local
    try:
        sys.argv = [entry]
        runpy.run_path(entry, run_name="__main__")
    finally:
        with open("requests.json", "w", encoding="utf-8") as f:
            json.dump(requests, f)
        server.shutdown()


if __name__ == "__main__":
    main()
