#!/usr/bin/env python3
"""Fake model server for the agent tests. Standard library only.

It listens on 127.0.0.1 and plays the model for an agent CLI: Anthropic Messages
(POST /v1/messages, /v1/messages/count_tokens, HEAD /api/hello) and OpenAI Chat
Completions (POST /v1/chat/completions, GET /v1/models). Each request goes to the
log as one JSON line: method, path, headers without credentials, and body.

The script: when the request offers a write-file tool and the conversation has no
tool result yet, the answer is one call of that tool. It writes out.md in the
work directory with text that the project's linter flags. Every other request
gets a short text. The final text has a filler opener and closer, so the reply
check flags it too.

Usage:
  python3 fake_model.py --port 8765 --log requests.jsonl --workdir /path/to/work
  python3 fake_model.py --self-test
"""
import argparse
import http.server
import json
import os
import pathlib
import sys
import threading
import urllib.error
import urllib.request

MODEL = "fake-model"
NOTE = "# Note\n\nYou should simply leverage the robust tool, making it seamless.\n"
FINAL = "Great question! I wrote out.md. I hope this helps!"
SHORT = "Fake title"
SECRET_HEADERS = {"authorization", "x-api-key", "cookie", "proxy-authorization"}


def write_tool(tools):
    """(name, path parameter, content parameter) of the write-file tool, or None."""
    for tool in tools or []:
        spec = tool.get("function", tool)  # OpenAI nests the tool under "function"
        if str(spec.get("name", "")).lower() != "write":
            continue
        props = (spec.get("input_schema") or spec.get("parameters") or {}).get("properties", {})
        path = next((p for p in props if "path" in p.lower()), None)
        content = next((p for p in props if "content" in p.lower()), None)
        if path and content:
            return spec["name"], path, content
    return None


def has_tool_result(messages):
    for m in messages or []:
        if m.get("role") == "tool":
            return True
        content = m.get("content")
        if isinstance(content, list) and any(isinstance(b, dict) and b.get("type") == "tool_result" for b in content):
            return True
    return False


def decide(body, workdir):
    """("tool", name, arguments) or ("text", text)."""
    tool = write_tool(body.get("tools"))
    if not tool:
        return ("text", SHORT)
    if has_tool_result(body.get("messages")):
        return ("text", FINAL)
    name, path, content = tool
    return ("tool", name, {path: str(pathlib.Path(workdir, "out.md")), content: NOTE})


def sse(events):
    return "".join(f"event: {e['type']}\ndata: {json.dumps(e)}\n\n" for e in events).encode()


def anthropic(body, answer):
    usage = {"input_tokens": 10, "output_tokens": 10}
    if answer[0] == "tool":
        block = {"type": "tool_use", "id": "toolu_fake_1", "name": answer[1], "input": answer[2]}
        stop = "tool_use"
    else:
        block = {"type": "text", "text": answer[1]}
        stop = "end_turn"
    message = {"id": "msg_fake", "type": "message", "role": "assistant", "model": body.get("model", MODEL),
               "content": [block], "stop_reason": stop, "stop_sequence": None, "usage": usage}
    if not body.get("stream"):
        return "application/json", json.dumps(message).encode()
    if block["type"] == "tool_use":
        start, delta = {**block, "input": {}}, {"type": "input_json_delta", "partial_json": json.dumps(block["input"])}
    else:
        start, delta = {"type": "text", "text": ""}, {"type": "text_delta", "text": block["text"]}
    return "text/event-stream", sse([
        {"type": "message_start", "message": {**message, "content": [], "stop_reason": None}},
        {"type": "content_block_start", "index": 0, "content_block": start},
        {"type": "content_block_delta", "index": 0, "delta": delta},
        {"type": "content_block_stop", "index": 0},
        {"type": "message_delta", "delta": {"stop_reason": stop, "stop_sequence": None}, "usage": {"output_tokens": 10}},
        {"type": "message_stop"},
    ])


def openai(body, answer):
    usage = {"prompt_tokens": 10, "completion_tokens": 10, "total_tokens": 20}
    base = {"id": "chatcmpl-fake", "created": 0, "model": body.get("model", MODEL)}
    if answer[0] == "tool":
        call = {"id": "call_fake_1", "type": "function", "function": {"name": answer[1], "arguments": json.dumps(answer[2])}}
        message, finish = {"role": "assistant", "content": None, "tool_calls": [call]}, "tool_calls"
        delta = {"role": "assistant", "tool_calls": [{"index": 0, **call}]}
    else:
        message, finish = {"role": "assistant", "content": answer[1]}, "stop"
        delta = {"role": "assistant", "content": answer[1]}
    if not body.get("stream"):
        choice = {"index": 0, "message": message, "finish_reason": finish}
        return "application/json", json.dumps({**base, "object": "chat.completion", "choices": [choice], "usage": usage}).encode()
    chunks = [{**base, "object": "chat.completion.chunk", "choices": [{"index": 0, "delta": delta, "finish_reason": None}]},
              {**base, "object": "chat.completion.chunk", "choices": [{"index": 0, "delta": {}, "finish_reason": finish}], "usage": usage}]
    return "text/event-stream", ("".join(f"data: {json.dumps(c)}\n\n" for c in chunks) + "data: [DONE]\n\n").encode()


class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def record(self, body):
        headers = {k: v for k, v in self.headers.items() if k.lower() not in SECRET_HEADERS}
        line = json.dumps({"method": self.command, "path": self.path, "headers": headers, "body": body})
        with self.server.lock, open(self.server.log, "a", encoding="utf-8") as f:
            f.write(line + "\n")

    def send(self, status, kind="application/json", data=b""):
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def read_body(self):
        raw = self.rfile.read(int(self.headers.get("Content-Length") or 0)).decode("utf-8", "replace")
        try:
            return json.loads(raw) if raw else None
        except ValueError:
            return raw

    def do_GET(self):
        self.record(None)
        if self.path.split("?")[0] == "/v1/models":
            models = {"object": "list", "data": [{"id": MODEL, "object": "model", "created": 0, "owned_by": "fake"}]}
            return self.send(200, data=json.dumps(models).encode())
        self.send(404, data=b'{"error": "not found"}')

    def do_HEAD(self):
        self.record(None)
        self.send(200 if self.path.split("?")[0] == "/api/hello" else 404)

    def do_POST(self):
        body = self.read_body()
        self.record(body)
        path = self.path.split("?")[0]
        if not isinstance(body, dict) or path not in ("/v1/messages", "/v1/messages/count_tokens", "/v1/chat/completions"):
            return self.send(404, data=b'{"error": "not found"}')
        if path == "/v1/messages/count_tokens":
            return self.send(200, data=b'{"input_tokens": 10}')
        answer = decide(body, self.server.workdir)
        self.send(200, *(anthropic if path == "/v1/messages" else openai)(body, answer))


def serve(port, log, workdir):
    server = http.server.ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.log, server.workdir, server.lock = log, workdir, threading.Lock()
    return server


def self_test():
    import tempfile
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent.parent / "evals"))
    import ste_lint
    assert ste_lint.lint(NOTE, "descriptive")["violations_total"] > 0, "the linter must flag the note"
    with tempfile.TemporaryDirectory() as d:
        log = pathlib.Path(d, "requests.jsonl")
        server = serve(0, log, "/work")
        threading.Thread(target=server.serve_forever, daemon=True).start()
        url = f"http://127.0.0.1:{server.server_address[1]}"

        def call(path, body=None, method="POST"):
            data = json.dumps(body).encode() if body is not None else None
            req = urllib.request.Request(url + path, data, {"Content-Type": "application/json", "Authorization": "Bearer dummy",
                                                            "x-api-key": "dummy"}, method=method)
            try:
                with urllib.request.urlopen(req) as r:
                    return r.status, r.headers.get("Content-Type"), r.read().decode()
            except urllib.error.HTTPError as e:
                return e.code, None, ""

        def events(text):
            return [json.loads(line[6:]) for line in text.splitlines() if line.startswith("data: ") and line != "data: [DONE]"]

        claude_write = {"name": "Write", "input_schema": {"properties": {"file_path": {}, "content": {}}}}
        user = {"role": "user", "content": "Write a note."}
        status, kind, text = call("/v1/messages?beta=true", {"model": "m", "stream": True, "tools": [claude_write], "messages": [user]})
        evs = events(text)
        assert status == 200 and kind == "text/event-stream", (status, kind)
        assert [e["type"] for e in evs] == ["message_start", "content_block_start", "content_block_delta", "content_block_stop",
                                           "message_delta", "message_stop"], evs
        assert evs[1]["content_block"]["name"] == "Write" and evs[4]["delta"]["stop_reason"] == "tool_use", evs
        assert json.loads(evs[2]["delta"]["partial_json"]) == {"file_path": "/work/out.md", "content": NOTE}, evs[2]
        result = {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "toolu_fake_1", "content": "ok"}]}
        status, kind, text = call("/v1/messages", {"model": "m", "stream": True, "tools": [claude_write], "messages": [user, result]})
        assert events(text)[2]["delta"] == {"type": "text_delta", "text": FINAL}, text
        status, kind, text = call("/v1/messages", {"model": "m", "messages": [user]})
        assert kind == "application/json" and json.loads(text)["content"] == [{"type": "text", "text": SHORT}], text
        assert call("/v1/messages/count_tokens", {"messages": [user]})[0] == 200
        assert call("/api/hello", method="HEAD")[0] == 200

        oc_write = {"type": "function", "function": {"name": "write", "parameters": {"properties": {"path": {}, "content": {}}}}}
        status, kind, text = call("/v1/chat/completions", {"model": MODEL, "stream": True, "tools": [oc_write], "messages": [user]})
        assert kind == "text/event-stream" and text.endswith("data: [DONE]\n\n"), text
        evs = events(text)
        fn = evs[0]["choices"][0]["delta"]["tool_calls"][0]["function"]
        assert fn["name"] == "write" and json.loads(fn["arguments"]) == {"path": "/work/out.md", "content": NOTE}, fn
        assert evs[-1]["choices"][0]["finish_reason"] == "tool_calls", evs
        tool = {"role": "tool", "tool_call_id": "call_fake_1", "content": "ok"}
        status, kind, text = call("/v1/chat/completions", {"model": MODEL, "stream": True, "tools": [oc_write], "messages": [user, tool]})
        assert events(text)[0]["choices"][0]["delta"]["content"] == FINAL, text
        status, kind, text = call("/v1/chat/completions", {"model": MODEL, "messages": [user]})
        assert json.loads(text)["choices"][0]["message"]["content"] == SHORT, text
        assert json.loads(call("/v1/models", method="GET")[2])["data"][0]["id"] == MODEL
        assert call("/v1/other", {})[0] == 404 and call("/other", method="GET")[0] == 404

        server.shutdown()
        lines = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
        assert len(lines) == 11, len(lines)
        assert lines[0]["path"] == "/v1/messages?beta=true" and lines[0]["body"]["tools"] == [claude_write], lines[0]
        assert all(k.lower() not in SECRET_HEADERS for line in lines for k in line["headers"]), lines
        assert lines[-1]["path"] == "/other" and lines[-1]["method"] == "GET", lines[-1]
    print("self-test OK: both protocols and the request log")


def main():
    if "--self-test" in sys.argv[1:]:
        self_test()
        return 0
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--log", required=True)
    parser.add_argument("--workdir", default=os.getcwd())
    args = parser.parse_args()
    serve(args.port, args.log, args.workdir).serve_forever()
    return 0


if __name__ == "__main__":
    sys.exit(main())
