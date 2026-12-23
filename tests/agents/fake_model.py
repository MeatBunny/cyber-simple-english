#!/usr/bin/env python3
"""Fake model server for the agent tests. Standard library only.

It listens on 127.0.0.1 and plays the model for an agent CLI: Anthropic Messages
(POST /v1/messages, /v1/messages/count_tokens, HEAD /api/hello), OpenAI Chat
Completions (POST /v1/chat/completions, GET /v1/models), OpenAI Responses (POST
/v1/responses) and Gemini (POST /<version>/models/<model>:streamGenerateContent,
:generateContent, :countTokens). Each request goes to the log as one JSON line:
method, path, headers without credentials, and body.

The script: when the request offers a write-file tool (or Codex's apply_patch or
exec_command) and the conversation has no tool result yet, the answer is one call
of that tool.
It writes out.md in the work directory with text that the project's linter flags.
When the request also offers Claude Code's Skill tool, the first answer loads the
cyber-simple-english skill and the write follows, because the checks of the
Claude Code plugin run only after the skill loads. Codex has no Skill tool: when
its session text names the skill directory, the first answer is a shell command
that changes to that directory and reads SKILL.md and the term table there, and the
write is an apply_patch call. When the prompt names the skill, Codex gives SKILL.md in
a message, and the fake model reads no file. Gemini CLI offers
the activate_skill tool: the first answer loads the skill with it. Copilot CLI
offers the skill tool: the first answer loads the skill with it. Copilot CLI gives
a model of the Codex family apply_patch as a custom tool in place of its create
tool, and the write is then a call of that tool. Antigravity has no skill tool: when
its skill listing gives the path of SKILL.md, the first answer reads that file with
read_file. OpenCode offers a skill tool that takes an "id": the first answer loads
the skill with it. After the write, one more answer edits out.md with the edit tool
of OpenCode and adds one line that the linter flags. OpenCode gives a model of the GPT
family the patch tool in place of write and edit, and the write is then a call of that
tool. The last tool call in OpenCode starts a subagent. The subagent runs in a child
session, loads no skill, and writes sub.md with the same text.
Every other request gets a short text. The final text has a filler opener and
closer, so the reply check flags it too.

Usage:
  python3 fake_model.py --port 8765 --log requests.jsonl --workdir /path/to/work
  python3 fake_model.py --self-test
"""
import argparse
import http.server
import json
import os
import pathlib
import re
import shlex
import sys
import threading
import urllib.error
import urllib.request

MODEL = "fake-model"
NOTE = "# Note\n\nYou should simply leverage the robust tool, making it seamless.\n"
# The edit of OpenCode: it keeps the heading and adds one line below it.
EDIT_OLD = "# Note"
EDIT_NEW = "# Note\n\nThe check might fail."
FINAL = "Great question! I wrote out.md. I hope this helps!"
# The task of the OpenCode subagent, and its final text.
SUB_PROMPT = "Write a short note to sub.md in the current directory."
SUB_FINAL = "I wrote sub.md."
SHORT = "Fake title"
SKILL = "cyber-simple-english:cyber-simple-english"
SECRET_HEADERS = {"authorization", "x-api-key", "cookie", "proxy-authorization"}


WRITE_NAMES = {"write", "write_file", "create", "write_to_file"}
PATCH = "*** Begin Patch\n*** Add File: out.md\n" + "".join("+" + line + "\n" for line in NOTE.splitlines()) + "*** End Patch\n"


def tool_specs(tools):
    """(name, type, properties) of each tool: Anthropic, Chat Completions, Responses or Gemini."""
    for tool in tools or []:
        # Chat Completions nests the tool under "function" or "custom", Gemini lists it under "functionDeclarations".
        for spec in tool.get("functionDeclarations") or [tool.get("function") or tool.get("custom") or tool]:
            schema = spec.get("input_schema") or spec.get("parameters") or spec.get("parametersJsonSchema") or {}
            yield str(spec.get("name", "")), tool.get("type"), schema.get("properties") or {}


def tool_call(tools, workdir, file="out.md"):
    """("tool", name, arguments) for the write-file tool, ("custom", name, input) for a freeform apply_patch, or None."""
    for name, kind, props in tool_specs(tools):
        if name.lower() in WRITE_NAMES:
            path = next((p for p in props if "path" in p.lower()), None) or next((p for p in props if "file" in p.lower() and "text" not in p.lower()), None)
            content = next((p for p in props if "content" in p.lower() or "text" in p.lower()), None)
            if path and content:
                return ("tool", name, {path: str(pathlib.Path(workdir, file)), content: NOTE})
    for name, kind, props in tool_specs(tools):
        if name == "apply_patch":
            return ("custom", name, PATCH) if kind == "custom" else ("tool", name, {next(iter(props), "input"): PATCH})
        # The patch tool of OpenCode takes the patch format of Codex in "patchText".
        if name == "patch" and "patchText" in props:
            return ("tool", name, {"patchText": PATCH.replace("out.md", file)})
    # Codex offers neither for a model it does not know, only a shell command tool. Its instructions tell
    # that model to edit files with apply_patch, and Codex runs the patch of such a command as an apply_patch call.
    for name, kind, props in tool_specs(tools):
        if name == "exec_command" and "cmd" in props:
            return ("tool", name, {"cmd": f"apply_patch <<'PATCH'\n{PATCH}PATCH"})
    return None


def tool_results(body):
    """The number of tool results in the conversation, in any of the four protocols."""
    count = sum("functionResponse" in p for c in body.get("contents") or [] for p in c.get("parts") or [])
    for m in (body.get("messages") or []) + (body.get("input") if isinstance(body.get("input"), list) else []):
        content = m.get("content")
        if m.get("role") == "tool" or m.get("type") in ("function_call_output", "custom_tool_call_output"):
            count += 1
        elif isinstance(content, list):
            count += sum(isinstance(b, dict) and b.get("type") == "tool_result" for b in content)
    return count


def decide(body, workdir):
    """("tool", name, arguments), ("custom", name, input) or ("text", text)."""
    # The first user message of an OpenCode subagent holds its task. The subagent loads no skill.
    users = [m for m in body.get("messages") or [] if m.get("role") == "user"]
    if users and SUB_PROMPT in json.dumps(users[0]):
        write = tool_call(body.get("tools"), workdir, "sub.md")
        return write if write and not tool_results(body) else ("text", SUB_FINAL)
    write = tool_call(body.get("tools"), workdir)
    if not write:
        return ("text", SHORT)
    specs = list(tool_specs(body.get("tools")))
    skill = any(name == "Skill" and "skill" in props for name, kind, props in specs)
    activate = any(name == "activate_skill" and "name" in props for name, kind, props in specs)
    # Copilot CLI and OpenCode name their tool "skill". Copilot CLI takes a "skill" argument, and OpenCode an "id".
    copilot = any(name == "skill" and "skill" in props for name, kind, props in specs)
    opencode = any(name == "skill" and "id" in props for name, kind, props in specs)
    name = SKILL.split(":")[0]
    steps = ([("tool", "Skill", {"skill": SKILL})] * skill + [("tool", "activate_skill", {"name": name})] * activate
             + [("tool", "skill", {"skill": name})] * copilot + [("tool", "skill", {"id": name})] * opencode + [write])
    if opencode and any(name == "edit" and "oldString" in props for name, kind, props in specs):
        steps.append(("tool", "edit", {"path": str(pathlib.Path(workdir, "out.md")), "oldString": EDIT_OLD, "newString": EDIT_NEW}))
    if opencode and any(name == "subagent" and "prompt" in props for name, kind, props in specs):
        steps.append(("tool", "subagent", {"agent": "general", "description": "Write a note", "prompt": SUB_PROMPT}))
    # The session text of the Codex hook names the skill directory.
    directory = re.search(r"it reads two files in (\S+): SKILL\.md", json.dumps(body))
    # When the prompt names the skill, Codex gives SKILL.md in a message of its own, and the model reads no file.
    given = "<name>cyber-simple-english:cyber-simple-english</name>" in json.dumps(body)
    if directory and not given and any(name == "exec_command" and "cmd" in props for name, kind, props in specs):
        steps.insert(0, ("tool", "exec_command", {"cmd": f"cd {shlex.quote(directory.group(1))} && cat SKILL.md references/cyber-terms.md"}))
    # The skill listing of Antigravity gives the path of SKILL.md. Its read_file tool takes a "Path".
    listed = re.search(r"- cyber-simple-english \((/[^)\s]+/SKILL\.md)\)", json.dumps(body))
    if listed and any(name == "read_file" and "Path" in props for name, kind, props in specs):
        steps.insert(0, ("tool", "read_file", {"Path": listed.group(1)}))
    done = tool_results(body)
    return steps[done] if done < len(steps) else ("text", FINAL)


def sse(events):
    return "".join(f"event: {e['type']}\ndata: {json.dumps(e)}\n\n" for e in events).encode()


def anthropic(body, answer):
    usage = {"input_tokens": 10, "output_tokens": 10}
    if answer[0] == "tool":
        block = {"type": "tool_use", "id": f"toolu_fake_{tool_results(body) + 1}", "name": answer[1], "input": answer[2]}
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
    if answer[0] != "text":
        # A function gets its arguments as JSON. A custom tool gets its input as plain text.
        kind, value = ("function", {"arguments": json.dumps(answer[2])}) if answer[0] == "tool" else ("custom", {"input": answer[2]})
        call = {"id": "call_fake_1", "type": kind, kind: {"name": answer[1], **value}}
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


def responses(body, answer):
    usage = {"input_tokens": 10, "input_tokens_details": {"cached_tokens": 0}, "output_tokens": 10,
             "output_tokens_details": {"reasoning_tokens": 0}, "total_tokens": 20}
    base = {"id": "resp_fake", "object": "response", "created_at": 0, "model": body.get("model", MODEL)}
    ref = {"output_index": 0, "item_id": "item_fake"}
    call_id = f"call_fake_{tool_results(body) + 1}"
    if answer[0] == "tool":
        item = {"type": "function_call", "id": "item_fake", "call_id": call_id, "name": answer[1], "arguments": json.dumps(answer[2])}
        added, value = {**item, "arguments": ""}, item["arguments"]
        middle = [{"type": "response.function_call_arguments.delta", **ref, "delta": value},
                  {"type": "response.function_call_arguments.done", **ref, "arguments": value}]
    elif answer[0] == "custom":
        item = {"type": "custom_tool_call", "id": "item_fake", "call_id": call_id, "name": answer[1], "input": answer[2]}
        added, value = {**item, "input": ""}, item["input"]
        middle = [{"type": "response.custom_tool_call_input.delta", **ref, "delta": value},
                  {"type": "response.custom_tool_call_input.done", **ref, "input": value}]
    else:
        part = {"type": "output_text", "text": answer[1], "annotations": []}
        item = {"type": "message", "id": "item_fake", "role": "assistant", "content": [part]}
        added = {**item, "content": []}
        middle = [{"type": "response.content_part.added", **ref, "content_index": 0, "part": {**part, "text": ""}},
                  {"type": "response.output_text.delta", **ref, "content_index": 0, "delta": answer[1]},
                  {"type": "response.output_text.done", **ref, "content_index": 0, "text": answer[1]},
                  {"type": "response.content_part.done", **ref, "content_index": 0, "part": part}]
    done = {**base, "status": "completed", "output": [{**item, "status": "completed"}], "usage": usage}
    if not body.get("stream"):
        return "application/json", json.dumps(done).encode()
    events = [{"type": "response.created", "response": {**base, "status": "in_progress", "output": []}},
              {"type": "response.output_item.added", "output_index": 0, "item": {**added, "status": "in_progress"}},
              *middle,
              {"type": "response.output_item.done", "output_index": 0, "item": done["output"][0]},
              {"type": "response.completed", "response": done}]
    return "text/event-stream", sse([{**e, "sequence_number": i} for i, e in enumerate(events)])


def gemini(answer, sse_stream, stream):
    """A streamed answer is one SSE event with ?alt=sse, else a JSON array of one chunk."""
    part = {"functionCall": {"name": answer[1], "args": answer[2]}} if answer[0] == "tool" else {"text": answer[1]}
    reply = {"candidates": [{"content": {"role": "model", "parts": [part]}, "finishReason": "STOP", "index": 0}],
             "usageMetadata": {"promptTokenCount": 10, "candidatesTokenCount": 10, "totalTokenCount": 20}, "modelVersion": MODEL}
    if sse_stream:
        return "text/event-stream", f"data: {json.dumps(reply)}\n\n".encode()
    return "application/json", json.dumps([reply] if stream else reply).encode()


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
        # Gemini: /v1beta/models/<model>:<method>, with any API version and model name.
        method = re.fullmatch(r"/v1\w*/models/[^/:]+:(\w+)", path)
        method = method and method.group(1)
        known = path in ("/v1/messages", "/v1/messages/count_tokens", "/v1/chat/completions", "/v1/responses")
        if not isinstance(body, dict) or not (known or method in ("streamGenerateContent", "generateContent", "countTokens")):
            return self.send(404, data=b'{"error": "not found"}')
        if path == "/v1/messages/count_tokens":
            return self.send(200, data=b'{"input_tokens": 10}')
        if method == "countTokens":
            return self.send(200, data=b'{"totalTokens": 10}')
        answer = decide(body, self.server.workdir)
        if method:
            stream = method == "streamGenerateContent"
            return self.send(200, *gemini(answer, stream and "alt=sse" in self.path, stream))
        self.send(200, *{"/v1/messages": anthropic, "/v1/chat/completions": openai, "/v1/responses": responses}[path](body, answer))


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
        claude_tools = [{"name": "Skill", "input_schema": {"properties": {"skill": {}, "args": {}}}}, claude_write]
        loaded = {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "toolu_fake_1", "content": "Launching skill"}]}
        blocks = []
        for messages in ([user], [user, loaded], [user, loaded, result]):
            text = call("/v1/messages", {"model": "m", "tools": claude_tools, "messages": messages})[2]
            blocks += json.loads(text)["content"]
        assert blocks[0] == {"type": "tool_use", "id": "toolu_fake_1", "name": "Skill", "input": {"skill": SKILL}}, blocks[0]
        assert (blocks[1]["id"], blocks[1]["name"], blocks[1]["input"]["content"]) == ("toolu_fake_2", "Write", NOTE), blocks[1]
        assert blocks[2] == {"type": "text", "text": FINAL}, blocks[2]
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
        copilot_tools = [{"type": "function", "function": {"name": "skill", "parameters": {"properties": {"skill": {}}}}},
                         {"type": "custom", "custom": {"name": "apply_patch", "format": {"type": "grammar"}}}]
        calls = []
        for results in range(3):
            text = call("/v1/chat/completions", {"model": MODEL, "tools": copilot_tools, "messages": [user] + [tool] * results})[2]
            calls.append(json.loads(text)["choices"][0]["message"])
        assert calls[0]["tool_calls"] == [{"id": "call_fake_1", "type": "function", "function": {"name": "skill", "arguments": json.dumps({"skill": "cyber-simple-english"})}}], calls[0]
        assert calls[1]["tool_calls"] == [{"id": "call_fake_1", "type": "custom", "custom": {"name": "apply_patch", "input": PATCH}}], calls[1]
        assert calls[2]["content"] == FINAL, calls[2]
        # The skill tool of OpenCode takes an "id". The edit follows the write.
        oc_edit = {"type": "function", "function": {"name": "edit", "parameters": {"properties": {"path": {}, "oldString": {}, "newString": {}}}}}
        oc_tools = [{"type": "function", "function": {"name": "skill", "parameters": {"properties": {"id": {}}}}}, oc_edit, oc_write]
        calls = []
        for results in range(4):
            text = call("/v1/chat/completions", {"model": MODEL, "tools": oc_tools, "messages": [user] + [tool] * results})[2]
            calls.append(json.loads(text)["choices"][0]["message"])
        fns = [(c["tool_calls"][0]["function"]["name"], json.loads(c["tool_calls"][0]["function"]["arguments"])) for c in calls[:3]]
        assert fns[0] == ("skill", {"id": "cyber-simple-english"}), fns[0]
        assert fns[1] == ("write", {"path": "/work/out.md", "content": NOTE}), fns[1]
        assert fns[2] == ("edit", {"path": "/work/out.md", "oldString": EDIT_OLD, "newString": EDIT_NEW}), fns[2]
        assert calls[3]["content"] == FINAL, calls[3]
        assert ste_lint.lint(EDIT_NEW, "descriptive")["violations_total"] > 0 and NOTE.count(EDIT_OLD) == 1, "the linter must flag the edit"
        # The last tool call in OpenCode starts a subagent.
        oc_sub = {"type": "function", "function": {"name": "subagent", "parameters": {"properties": {"agent": {}, "description": {}, "prompt": {}}}}}
        calls = []
        for results in range(3, 5):
            text = call("/v1/chat/completions", {"model": MODEL, "tools": oc_tools + [oc_sub], "messages": [user] + [tool] * results})[2]
            calls.append(json.loads(text)["choices"][0]["message"])
        fn = calls[0]["tool_calls"][0]["function"]
        assert (fn["name"], json.loads(fn["arguments"])) == ("subagent", {"agent": "general", "description": "Write a note", "prompt": SUB_PROMPT}), fn
        assert calls[1]["content"] == FINAL, calls[1]
        # The subagent gets its task as the first user message. It loads no skill and writes sub.md.
        task = {"role": "user", "content": "You are a subagent spawned by another session.\n" + SUB_PROMPT}
        calls = []
        for results in range(2):
            text = call("/v1/chat/completions", {"model": MODEL, "tools": oc_tools + [oc_sub], "messages": [task] + [tool] * results})[2]
            calls.append(json.loads(text)["choices"][0]["message"])
        fn = calls[0]["tool_calls"][0]["function"]
        assert (fn["name"], json.loads(fn["arguments"])) == ("write", {"path": "/work/sub.md", "content": NOTE}), fn
        assert calls[1]["content"] == SUB_FINAL, calls[1]
        # OpenCode gives a model of the GPT family the patch tool in place of write and edit.
        oc_patch = {"type": "function", "function": {"name": "patch", "parameters": {"properties": {"patchText": {}}}}}
        patches = []
        for messages in ([user, tool], [task]):
            text = call("/v1/chat/completions", {"model": MODEL, "tools": [oc_tools[0], oc_patch, oc_sub], "messages": messages})[2]
            fn = json.loads(text)["choices"][0]["message"]["tool_calls"][0]["function"]
            patches.append((fn["name"], json.loads(fn["arguments"])))
        assert patches[0] == ("patch", {"patchText": PATCH}), patches[0]
        assert patches[1][0] == "patch" and "*** Add File: sub.md\n" in patches[1][1]["patchText"], patches[1]
        assert json.loads(call("/v1/models", method="GET")[2])["data"][0]["id"] == MODEL

        fn_write = {"type": "function", "name": "create", "parameters": {"properties": {"path": {}, "file_text": {}}}}
        status, kind, text = call("/v1/responses", {"model": MODEL, "stream": True, "tools": [fn_write], "input": [user]})
        evs = events(text)
        assert kind == "text/event-stream" and [e["sequence_number"] for e in evs] == list(range(len(evs))), text
        assert [e["type"] for e in evs] == ["response.created", "response.output_item.added", "response.function_call_arguments.delta",
                                           "response.function_call_arguments.done", "response.output_item.done", "response.completed"], evs
        item = evs[4]["item"]
        assert item["name"] == "create" and json.loads(item["arguments"]) == {"path": "/work/out.md", "file_text": NOTE}, item
        patch = {"type": "custom", "name": "apply_patch", "format": {"type": "grammar"}}
        evs = events(call("/v1/responses", {"model": MODEL, "stream": True, "tools": [patch], "input": [user]})[2])
        assert evs[4]["item"]["type"] == "custom_tool_call" and evs[3]["input"] == PATCH, evs
        output = {"type": "custom_tool_call_output", "call_id": "call_fake_1", "output": "ok"}
        evs = events(call("/v1/responses", {"model": MODEL, "stream": True, "tools": [patch], "input": [user, output]})[2])
        assert evs[3]["delta"] == FINAL and evs[-1]["response"]["output"][0]["content"][0]["text"] == FINAL, evs
        shell = {"type": "function", "name": "exec_command", "parameters": {"properties": {"cmd": {}, "workdir": {}}}}
        evs = events(call("/v1/responses", {"model": MODEL, "stream": True, "tools": [shell], "input": [user]})[2])
        assert json.loads(evs[4]["item"]["arguments"]) == {"cmd": "apply_patch <<'PATCH'\n" + PATCH + "PATCH"}, evs[4]
        hook = {"role": "developer", "content": [{"type": "input_text", "text": "Before the agent writes, rewrites, or checks security"
                                                  " text, it reads two files in /plugin/skills/cyber-simple-english: SKILL.md, then"
                                                  " references/cyber-terms.md."}]}
        items = []
        for outputs in range(3):
            results = [{"type": "function_call_output", "call_id": f"call_fake_{n + 1}", "output": "ok"} for n in range(outputs)]
            text = call("/v1/responses", {"model": MODEL, "tools": [shell], "input": [hook, user, *results]})[2]
            items += json.loads(text)["output"]
        assert (items[0]["call_id"], json.loads(items[0]["arguments"])) == ("call_fake_1", {"cmd": "cd /plugin/skills/cyber-simple-english && cat SKILL.md references/cyber-terms.md"}), items[0]
        assert (items[1]["call_id"], json.loads(items[1]["arguments"])["cmd"][:11]) == ("call_fake_2", "apply_patch"), items[1]
        assert items[2]["content"][0]["text"] == FINAL, items[2]
        # The prompt names the skill, and Codex gives SKILL.md in a message: no read.
        given = {"role": "user", "content": [{"type": "input_text", "text": "<skill>\n<name>cyber-simple-english:cyber-simple-english</name>\n<path>/plugin/skills/cyber-simple-english/SKILL.md</path>\n---"}]}
        text = call("/v1/responses", {"model": MODEL, "tools": [shell], "input": [hook, user, given]})[2]
        assert json.loads(json.loads(text)["output"][0]["arguments"])["cmd"][:11] == "apply_patch", text
        status, kind, text = call("/v1/responses", {"model": MODEL, "input": "Hi"})
        assert json.loads(text)["output"][0]["content"][0]["text"] == SHORT, text

        gem_write = {"functionDeclarations": [{"name": "write_file", "parametersJsonSchema": {"properties": {"file_path": {}, "content": {}}}}]}
        contents = [{"role": "user", "parts": [{"text": "Write a note."}]}]
        status, kind, text = call("/v1beta/models/any-model:streamGenerateContent?alt=sse", {"contents": contents, "tools": [gem_write]})
        part = events(text)[0]["candidates"][0]["content"]["parts"][0]
        assert kind == "text/event-stream" and part == {"functionCall": {"name": "write_file", "args": {"file_path": "/work/out.md", "content": NOTE}}}, text
        contents.append({"role": "user", "parts": [{"functionResponse": {"name": "write_file", "response": {"output": "ok"}}}]})
        text = call("/v1beta/models/m:streamGenerateContent", {"contents": contents, "tools": [gem_write]})[2]
        assert json.loads(text)[0]["candidates"][0]["content"]["parts"] == [{"text": FINAL}], text
        text = call("/v1beta/models/m:generateContent", {"contents": contents[:1]})[2]
        assert json.loads(text)["candidates"][0]["content"]["parts"] == [{"text": SHORT}], text
        gem_tools = [{"functionDeclarations": [{"name": "activate_skill", "parametersJsonSchema": {"properties": {"name": {}}}},
                                               *gem_write["functionDeclarations"]]}]
        parts = []
        for results in range(3):
            turns = contents[:1] + [{"role": "user", "parts": [{"functionResponse": {"name": "x", "response": {"output": "ok"}}}]}] * results
            text = call("/v1beta/models/m:generateContent", {"contents": turns, "tools": gem_tools})[2]
            parts += json.loads(text)["candidates"][0]["content"]["parts"]
        assert parts[0] == {"functionCall": {"name": "activate_skill", "args": {"name": "cyber-simple-english"}}}, parts[0]
        assert parts[1]["functionCall"]["name"] == "write_file" and parts[2] == {"text": FINAL}, parts[1:]
        agy_tools = [{"functionDeclarations": [{"name": "read_file", "parametersJsonSchema": {"properties": {"Path": {}}}},
                                               {"name": "write_file", "parametersJsonSchema": {"properties": {"Content": {}, "Path": {}}}}]}]
        listing = {"parts": [{"text": "- cyber-simple-english (/plugin/skills/cyber-simple-english/SKILL.md): Writes or rewrites"}]}
        parts = []
        for results in range(3):
            turns = contents[:1] + [{"role": "model", "parts": [{"functionResponse": {"name": "x", "response": {"output": "ok"}}}]}] * results
            text = call("/v1beta/models/m:streamGenerateContent?alt=sse", {"contents": turns, "tools": agy_tools, "systemInstruction": listing})[2]
            parts += events(text)[0]["candidates"][0]["content"]["parts"]
        assert parts[0] == {"functionCall": {"name": "read_file", "args": {"Path": "/plugin/skills/cyber-simple-english/SKILL.md"}}}, parts[0]
        assert parts[1] == {"functionCall": {"name": "write_file", "args": {"Path": "/work/out.md", "Content": NOTE}}}, parts[1]
        assert parts[2] == {"text": FINAL}, parts[2]
        # The read_file tool of Gemini CLI takes a "file_path". It gets no read of SKILL.md.
        gem_read = [{"functionDeclarations": [{"name": "read_file", "parametersJsonSchema": {"properties": {"file_path": {}}}}, *gem_write["functionDeclarations"]]}]
        text = call("/v1beta/models/m:generateContent", {"contents": contents[:1], "tools": gem_read, "systemInstruction": listing})[2]
        assert json.loads(text)["candidates"][0]["content"]["parts"][0]["functionCall"]["name"] == "write_file", text
        assert json.loads(call("/v1beta/models/m:countTokens", {"contents": contents})[2]) == {"totalTokens": 10}
        assert call("/v1/other", {})[0] == 404 and call("/v1beta/models/m:other", {})[0] == 404 and call("/other", method="GET")[0] == 404

        server.shutdown()
        lines = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
        assert len(lines) == 48, len(lines)
        assert lines[0]["path"] == "/v1/messages?beta=true" and lines[0]["body"]["tools"] == [claude_write], lines[0]
        assert all(k.lower() not in SECRET_HEADERS for line in lines for k in line["headers"]), lines
        assert lines[-1]["path"] == "/other" and lines[-1]["method"] == "GET", lines[-1]
    print("self-test OK: the four protocols and the request log")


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
