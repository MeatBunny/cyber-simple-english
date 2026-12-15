#!/usr/bin/env bash
# Runs one agent test inside a throwaway machine, as root: run.sh claude|opencode
# It installs the real agent CLI and this tree for a new user, points the agent at
# fake_model.py on 127.0.0.1, blocks that user's traffic off the machine, runs one
# headless prompt, and checks what reached the fake. Never run it on a workstation.
# shellcheck disable=SC2317 # check() runs the helpers by name
set -euo pipefail

agent=${1:?usage: run.sh claude|opencode}
tree=$(cd "$(dirname "$0")/../.." && pwd)
results=${RESULTS:-/var/tmp/cse-results}
user=csetest
home=/home/$user
work=$home/work
port=8765
log=$results/requests.jsonl
prompt="Write a short note to out.md in the current directory."

[ "$(id -u)" = 0 ] || { echo "run.sh runs as root" >&2; exit 2; }
rm -rf "$results"
mkdir -p "$results"
chmod -R a+rX "$tree"
id "$user" >/dev/null 2>&1 || useradd --no-create-home --home-dir "$home" --shell /bin/bash "$user"
rm -rf "$home"
install -d -o "$user" -g "$user" -m 0755 "$home" "$work"

as_user() {
  runuser -u "$user" -- env -i HOME="$home" USER="$user" LOGNAME="$user" LANG=C.UTF-8 SHELL=/bin/bash \
    PATH="$home/.local/bin:$home/.opencode/bin:/usr/local/bin:/usr/bin:/bin" "$@"
}

fails=0
check() {
  local name=$1 result=PASS
  shift
  "$@" || { result=FAIL; fails=1; }
  echo "$result $name" | tee -a "$results/assertions.txt"
}
has() { grep -qF -- "$1" "$2"; }

# True when a request carries the text in the message that returns a tool result (an
# Anthropic tool_result block or an OpenAI tool message) or in a message after it.
# Claude Code sends a PostToolUse finding as a separate message after the tool result.
after_tool_result() {
  python3 - "$log" "$1" <<'EOF'
import json, sys
log, text = sys.argv[1], sys.argv[2]
for line in open(log, encoding="utf-8"):
    body = json.loads(line)["body"]
    seen = False
    for m in body.get("messages", []) if isinstance(body, dict) else []:
        blocks = m.get("content") if isinstance(m.get("content"), list) else []
        seen = seen or m.get("role") == "tool" or any(isinstance(b, dict) and b.get("type") == "tool_result" for b in blocks)
        if seen and text in json.dumps(m):
            sys.exit(0)
sys.exit(1)
EOF
}

# True when one request carries every text in its system prompt: the Anthropic
# "system" field or a message with the system role, where Claude Code puts hook context.
in_system() {
  python3 - "$log" "$@" <<'EOF'
import json, sys
for line in open(sys.argv[1], encoding="utf-8"):
    body = json.loads(line)["body"]
    if not isinstance(body, dict):
        continue
    system = json.dumps([body.get("system")] + [m for m in body.get("messages", []) if m.get("role") == "system"])
    if all(json.dumps(text)[1:-1] in system for text in sys.argv[2:]):
        sys.exit(0)
sys.exit(1)
EOF
}

# Install the agent and this tree while the user can still reach the network.
case $agent in
  claude)
    as_user bash -c 'curl -fsSL https://claude.ai/install.sh | bash' >"$results/install.txt" 2>&1
    as_user claude --version >"$results/version.txt"
    as_user claude --help >"$results/help.txt" 2>&1
    as_user claude plugin marketplace add "$tree" >>"$results/install.txt" 2>&1
    as_user claude plugin install cyber-simple-english@cyber-simple-english >>"$results/install.txt" 2>&1
    ;;
  opencode)
    as_user bash -c 'curl -fsSL https://opencode.ai/v2/install | bash' >"$results/install.txt" 2>&1
    as_user opencode --version >"$results/version.txt"
    { as_user opencode --help; as_user opencode run --help; } >"$results/help.txt" 2>&1
    # OPENCODE_DISABLE_MODELS_FETCH is not in the docs: record if the binary knows it.
    grep -c -a OPENCODE_DISABLE_MODELS_FETCH "$(readlink -f "$home/.opencode/bin/opencode")" >"$results/models-fetch-knob.txt" || [ $? = 1 ]
    install -d -o "$user" -g "$user" "$home/.config/opencode"
    cat >"$home/.config/opencode/opencode.json" <<EOF
{
  "\$schema": "https://opencode.ai/config.json",
  "providers": {
    "fake": {
      "name": "Fake",
      "env": ["FAKE_API_KEY"],
      "package": "@opencode/ai/providers/openai-compatible",
      "settings": {"baseURL": "http://127.0.0.1:$port/v1"},
      "models": {"fake-model": {"name": "Fake model"}}
    }
  },
  "model": "fake/fake-model",
  "update": "disable",
  "share": "disabled",
  "instructions": ["$tree/rules/AGENTS.md"],
  "plugins": ["$tree/src/opencode"]
}
EOF
    chown "$user:" "$home/.config/opencode/opencode.json"
    # The configuration as OpenCode resolves it, to show which keys it took.
    as_user env -C "$work" opencode debug config >"$results/config.txt" 2>&1 || echo "exit status $?" >>"$results/config.txt"
    ;;
  *) echo "unknown agent: $agent" >&2; exit 2 ;;
esac

python3 "$tree/tests/agents/fake_model.py" --port "$port" --log "$log" --workdir "$work" &
fake=$!
trap 'kill $fake' EXIT
for _ in $(seq 50); do curl -s -o /dev/null "http://127.0.0.1:$port/" && break; sleep 0.1; done

uid=$(id -u "$user")
nft -f - <<EOF
table inet cse_test {
  chain out {
    type filter hook output priority 0; policy accept;
    meta skuid $uid oifname != "lo" counter reject
  }
}
EOF
check "a vendor address is unreachable for the test user" \
  bash -c "! runuser -u $user -- curl -sS --max-time 10 -o /dev/null https://api.anthropic.com 2>>'$results/blocked.txt'"
# The counter after the probe; firewall.txt has it after the agent, so the difference is the agent's packets.
nft list table inet cse_test >"$results/firewall-before.txt"
: >"$log"

set +e
case $agent in
  claude)
    as_user ANTHROPIC_BASE_URL="http://127.0.0.1:$port" ANTHROPIC_AUTH_TOKEN=dummy \
      CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1 CLAUDE_CODE_DISABLE_OFFICIAL_MARKETPLACE_AUTOINSTALL=1 \
      timeout 300 env -C "$work" claude -p "$prompt" --output-format stream-json --verbose --permission-mode acceptEdits \
      >"$results/output.jsonl" 2>"$results/stderr.txt"
    ;;
  opencode)
    as_user FAKE_API_KEY=dummy OPENCODE_DISABLE_MODELS_FETCH=1 \
      timeout 300 env -C "$work" opencode run --auto --format json -m fake/fake-model "$prompt" \
      >"$results/output.jsonl" 2>"$results/stderr.txt"
    ;;
esac
echo $? >"$results/exit-code.txt"
set -e
nft list table inet cse_test >"$results/firewall.txt"
cp -a "$work" "$results/work"

check "the agent exited with status 0" test "$(cat "$results/exit-code.txt")" = 0
check "out.md exists" test -s "$work/out.md"
check "the lint finding reaches the model with or after the write's tool result" after_tool_result "cyber-simple-english: out.md has"
case $agent in
  claude)
    check "the init event lists the plugin with no plugin errors" python3 -c '
import json, sys
init = next(e for e in map(json.loads, open(sys.argv[1])) if e.get("type") == "system" and e.get("subtype") == "init")
names = [p.get("name") for p in init.get("plugins", [])]
sys.exit(0 if "cyber-simple-english" in names and not init.get("plugin_errors") else 1)' "$results/output.jsonl"
    check "the SessionStart rule block reached the model" \
      in_system "CYBER SIMPLE ENGLISH SKILL ACTIVE AUTOMATICALLY" "Modals: can, will, must."
    check "the skill is listed in a request" has "cyber-simple-english:cyber-simple-english" "$log"
    check "the Stop hook message is in the output" has "cyber-simple-english reply check" "$results/output.jsonl"
    ;;
  opencode)
    check "the rules reached the system prompt" in_system "Modals: can, will, must."
    ;;
esac

echo "$( [ $fails = 0 ] && echo PASS || echo FAIL ) $agent" | tee -a "$results/assertions.txt"
exit $fails
