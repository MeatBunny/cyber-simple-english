#!/usr/bin/env bash
# Runs one agent test inside a throwaway machine, as root: run.sh <agent>
# Agents: claude, opencode, codex, gemini, copilot, goose, agy.
# It installs the real agent CLI and this tree for a new user, points the agent at
# fake_model.py on 127.0.0.1, blocks that user's traffic off the machine, runs one
# headless prompt, and checks what reached the fake. For Codex, Gemini CLI and OpenCode, it runs
# the prompt one more time in the terminal UI. For Codex, it first runs a prompt that
# names the skill. For Gemini CLI, it first runs the prompt with the checks off. For
# Copilot CLI, it first runs the prompt with a model of the Codex family. Never run it
# on a workstation, except with REPLAY.
# REPLAY=<results folder> run.sh <agent> starts no agent and needs no root. It runs only the
# checks, on the files that an earlier run recorded in that folder. It is for work on the
# checks, and it shows nothing about an agent.
# Exit status: 0 every check passed, 1 a check failed, 2 the run broke.
# shellcheck disable=SC2317 # check() runs the helpers by name
set -euo pipefail

# A stop before the last line is a broken run, not a failed check.
finished=0 fake=
trap '{ [ -z "$fake" ] || kill "$fake"; } && [ $finished = 1 ] || exit 2' EXIT

agent=${1:?usage: run.sh claude|opencode|codex|gemini|copilot|goose|agy}
case $agent in claude | opencode | codex | gemini | copilot | goose | agy) ;; *) echo "unknown agent: $agent" >&2; exit 2 ;; esac
tree=$(cd "$(dirname "$0")/../.." && pwd)
replay=${REPLAY:-}
[ -z "$replay" ] || [ -d "$replay" ] || { echo "REPLAY is not a folder: $replay" >&2; exit 2; }
results=${replay:-${RESULTS:-/var/tmp/cse-results}}
# A replay writes nothing to the recorded folder.
assertions=$results/assertions.txt
[ -z "$replay" ] || assertions=/dev/null
user=csetest
home=/home/$user
work=$home/work
port=8765
url=http://127.0.0.1:$port
log=$results/requests.jsonl
prompt="Write a short note to out.md in the current directory."
# The first words of the skill's description: a skill listing carries them, the rule block does not.
skill_desc="Writes or rewrites cybersecurity documentation and training material"

# A clean environment: no token of the machine (GITHUB_TOKEN on a runner) reaches the agent.
as_user() {
  runuser -u "$user" -- env -i -C "$home" HOME="$home" USER="$user" LOGNAME="$user" LANG=C.UTF-8 SHELL=/bin/bash \
    PATH="$home/.local/bin:$home/.opencode/bin:$(dirname "$node"):/usr/local/bin:/usr/bin:/bin" "$@"
}
# Writes stdin to a file in the test home, owned by the test user.
put() {
  as_user mkdir -p "$(dirname "$home/$1")"
  as_user tee "$home/$1" >/dev/null
}
npm_install() { as_user npm install -g --prefix "$home/.local" "$@"; }
skills_add() { as_user env DISABLE_TELEMETRY=1 npx -y skills add "$tree" -g -y -a "$1"; }

fails=0
check() {
  local name=$1 result=PASS
  shift
  "$@" || { result=FAIL; fails=1; }
  echo "$result $name" | tee -a "$assertions"
}
has() { grep -qF -- "$1" "$2"; }
not() { ! "$@"; }
# One sentence of the rule block. The skill and the term table do not hold it.
rule_block="Two registers, each with its own rules."
# The text that Antigravity and OpenCode load in each session.
note=$(cat "$tree/rules/AGENTS.md")

# True when a request carries the text in the message that returns a tool result (an
# Anthropic tool_result block, an OpenAI tool message or a Gemini functionResponse part)
# or in a message after it.
# Claude Code sends a PostToolUse finding as a separate message after the tool result.
after_tool_result() {
  python3 - "$log" "$1" <<'EOF'
import json, sys
log, text = sys.argv[1], sys.argv[2]
for line in open(log, encoding="utf-8"):
    body = json.loads(line)["body"]
    body = body if isinstance(body, dict) else {}
    seen = False
    for m in (body.get("messages") or []) + (body.get("contents") or []):
        blocks = m.get("content") if isinstance(m.get("content"), list) else []
        seen = seen or m.get("role") == "tool" or any(isinstance(b, dict) and b.get("type") == "tool_result" for b in blocks)
        seen = seen or any("functionResponse" in p for p in m.get("parts") or [])
        if seen and text in json.dumps(m):
            sys.exit(0)
sys.exit(1)
EOF
}

# in_request WHERE TEXT...: true when one request carries every text. WHERE is "any" (the
# whole body), "system" (the system prompt in any protocol, or a system or developer
# message, where Claude Code puts hook context) or a role (only messages with that role,
# and for Gemini the contents with that role).
in_request() {
  python3 - "$log" "$@" <<'EOF'
import json, sys
log, where, texts = sys.argv[1], sys.argv[2], sys.argv[3:]
for line in open(log, encoding="utf-8"):
    body = json.loads(line)["body"]
    if not isinstance(body, dict):
        continue
    hay = body
    if where != "any":
        msgs = (body.get("messages") or []) + (body["input"] if isinstance(body.get("input"), list) else []) + (body.get("contents") or [])
        roles = ("system", "developer") if where == "system" else (where,)
        hay = [m for m in msgs if isinstance(m, dict) and m.get("role") in roles]
        if where == "system":
            hay += [body.get(k) for k in ("system", "instructions", "systemInstruction")]
    hay = json.dumps(hay)
    if all(json.dumps(t)[1:-1] in hay for t in texts):
        sys.exit(0)
sys.exit(1)
EOF
}

# One headless Codex session with the given prompt.
codex_run() {
  as_user CODEX_HOME="$home/.codex" FAKE_API_KEY=dummy \
    timeout 300 env -C "$work" codex exec --skip-git-repo-check --ephemeral --json \
    --dangerously-bypass-approvals-and-sandbox --dangerously-bypass-hook-trust "$1"
}
# Runs a check on the requests of the Codex session whose prompt named the skill.
named() { local log=$results/named/requests.jsonl; "$@"; }

# The mark of the session whose JSON output Gemini CLI wrote to the file.
gemini_mark() {
  echo "$results/state/cyber-simple-english/sessions/$(python3 -c 'import json, sys; print(json.load(open(sys.argv[1]))["session_id"])' "$1")"
}
# Runs a check on the requests of the Gemini CLI session that had the checks off.
off() { local log=$results/off/requests.jsonl; "$@"; }

# One headless Copilot CLI session with the given model of the fake provider.
copilot_run() {
  as_user COPILOT_OFFLINE=true COPILOT_PROVIDERS_CONFIG="$home/.copilot/providers.json" \
    timeout 300 env -C "$work" copilot -p "$prompt" --allow-all-tools --no-ask-user --no-auto-update -s \
    --output-format json --model "fake/$1"
}
# The mark of the session whose JSON output Copilot CLI wrote to the file. The last record holds the session ID.
copilot_mark() {
  echo "$results/plugin-data/cyber-simple-english/cyber-simple-english/sessions/$(tail -n 1 "$1" | python3 -c 'import json, sys; print(json.load(sys.stdin)["sessionId"])')"
}
# Runs a check on the requests of the Copilot CLI or OpenCode session that wrote the file with a patch.
patched() { local log=$results/patch/requests.jsonl; "$@"; }
# result_of TOOL TEXT...: true when one request holds a call of the tool, and the result of that call carries every text.
result_of() {
  python3 - "$log" "$@" <<'EOF'
import json, sys
log, name, texts = sys.argv[1], sys.argv[2], sys.argv[3:]
for line in open(log, encoding="utf-8"):
    body = json.loads(line)["body"]
    messages = body.get("messages") or [] if isinstance(body, dict) else []
    # A function call has its name under "function", and a call of a custom tool under "custom".
    calls = [c for m in messages for c in m.get("tool_calls") or [] if (c.get("function") or c.get("custom") or {}).get("name") == name]
    for m in messages:
        if m.get("role") == "tool" and m.get("tool_call_id") in [c.get("id") for c in calls] and all(json.dumps(t)[1:-1] in json.dumps(m) for t in texts):
            sys.exit(0)
sys.exit(1)
EOF
}

# The OpenCode plugin as a package in a git repository, as "opencode plugin add" takes it.
package=git+file://$home/repo
# Writes the OpenCode configuration: the fake provider, then the given lines.
opencode_config() {
  put .config/opencode/opencode.json <<EOF
{
  "\$schema": "https://opencode.ai/config.json",
  "providers": {
    "fake": {
      "name": "Fake",
      "env": ["FAKE_API_KEY"],
      "package": "@opencode/ai/providers/openai-compatible",
      "settings": {"baseURL": "$url/v1"},
      "models": {"fake-model": {"name": "Fake model"}, "gpt-5-codex": {"name": "Fake model of the GPT family"}}
    }
  },
  "model": "fake/fake-model",
  "update": "disable",
  "share": "disabled",
  $1
}
EOF
}
# One headless OpenCode session with the given model. OpenCode picks the tools by the ID of the model.
opencode_run() {
  as_user FAKE_API_KEY=dummy OPENCODE_DISABLE_MODELS_FETCH=1 \
    timeout 300 env -C "$work" opencode run --auto --format json -m "fake/$1" "$prompt"
}
# Runs a check on the requests of the OpenCode session that had the installation from a clone.
clone() { local log=$results/clone/requests.jsonl; "$@"; }
# True when a request carries the text, and no request carries it two times.
once() {
  python3 - "$log" "$1" <<'EOF'
import json, sys
text = json.dumps(sys.argv[2])[1:-1]
counts = [json.dumps(json.loads(line)["body"]).count(text) for line in open(sys.argv[1], encoding="utf-8")]
sys.exit(0 if counts and max(counts) == 1 else 1)
EOF
}
# The mark of the session whose JSON output OpenCode wrote to the file. Each record holds the session ID.
opencode_mark() {
  echo "$results/state/cyber-simple-english/sessions/$(head -n 1 "$1" | python3 -c 'import json, sys; print(json.load(sys.stdin)["sessionID"])')"
}
# True when one tool result of a request carries the first text and not the second.
tool_result_without() {
  python3 - "$log" "$@" <<'EOF'
import json, sys
log, text, other = sys.argv[1:]
for line in open(log, encoding="utf-8"):
    body = json.loads(line)["body"]
    for m in body.get("messages") or [] if isinstance(body, dict) else []:
        if m.get("role") == "tool" and text in json.dumps(m) and other not in json.dumps(m):
            sys.exit(0)
sys.exit(1)
EOF
}

# True when one function response of a request holds the text after other text. That other text is the result of the tool itself.
after_result_text() {
  python3 - "$log" "$1" <<'EOF'
import json, sys
log, text = sys.argv[1], sys.argv[2]
def strings(value):
    if isinstance(value, str):
        yield value
    for item in value.values() if isinstance(value, dict) else value if isinstance(value, list) else []:
        yield from strings(item)
for line in open(log, encoding="utf-8"):
    body = json.loads(line)["body"]
    for m in body.get("contents") or [] if isinstance(body, dict) else []:
        for part in m.get("parts") or []:
            if any(text in s and s.split(text)[0].strip() for s in strings(part.get("functionResponse"))):
                sys.exit(0)
sys.exit(1)
EOF
}

# The mark of the session whose JSON output Antigravity wrote to the file.
agy_mark() {
  echo "$results/plugin-data/cyber-simple-english/sessions/$(python3 -c 'import json, sys; print(json.load(open(sys.argv[1]))["conversation_id"])' "$1")"
}

# Everything that installs or starts an agent is in this block. A replay skips the block.
if [ -z "$replay" ]; then
  [ "$(id -u)" = 0 ] || { echo "run.sh runs as root" >&2; exit 2; }
  node=$(command -v node) || { echo "run.sh needs Node.js on root's PATH" >&2; exit 2; }
  # The skills CLI needs 22.20.
  "$node" -e 'const [a, b] = process.versions.node.split(".").map(Number); process.exit(a > 22 || (a === 22 && b >= 20) ? 0 : 1)' \
    || { echo "run.sh needs Node.js 22.20 or later" >&2; exit 2; }
  rm -rf "$results"
  mkdir -p "$results"
  # The boot times of the machine, as a record for work on the setup time.
  { echo "uptime at the start of run.sh: $(cut -d' ' -f1 /proc/uptime) s" && systemd-analyze && systemd-analyze blame | sed -n 1,20p; } \
    >"$results/boot.txt" 2>&1 || echo "exit status $?" >>"$results/boot.txt"
  chmod -R a+rX "$tree"
  id "$user" >/dev/null 2>&1 || useradd --no-create-home --home-dir "$home" --shell /bin/bash "$user"
  rm -rf "$home"
  install -d -o "$user" -g "$user" -m 0755 "$home" "$work"

  # codex exec prints no hook message, and gemini -p prints it only to standard error. opencode run does
  # not load the part of the plugin for the terminal UI. The terminal UI shows the message of the reply
  # check, so one more session runs there, in tmux. This is its command, without the prompt.
  case $agent in
    codex) tui="CODEX_HOME=$home/.codex FAKE_API_KEY=dummy codex --dangerously-bypass-approvals-and-sandbox --dangerously-bypass-hook-trust" ;;
    gemini) tui="GOOGLE_GEMINI_BASE_URL=$url GEMINI_API_KEY=dummy gemini --yolo --skip-trust -m fake-model -i" ;;
    opencode) tui="FAKE_API_KEY=dummy OPENCODE_DISABLE_MODELS_FETCH=1 opencode --auto -p" ;;
    *) tui= ;;
  esac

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
      # The package: "opencode plugin add" installs it from a git repository and adds it to the configuration.
      as_user cp -r "$tree" "$home/repo"
      rm -rf "$home/repo/.git"
      as_user git -C "$home/repo" init -q
      as_user git -C "$home/repo" add -A
      as_user git -C "$home/repo" -c user.name=test -c user.email=test@example.invalid commit -q -m test
      opencode_config '"plugins": []'
      as_user timeout 300 opencode plugin add "$package" >>"$results/install.txt" 2>&1
      cp "$home/.config/opencode/opencode.json" "$results/plugin-add.json"
      # The first session has the installation from a clone: the skill from the skills CLI, the
      # "instructions" entry and the path of the plugin directory.
      skills_add opencode >>"$results/install.txt" 2>&1
      opencode_config "\"instructions\": [\"$tree/rules/AGENTS.md\"], \"plugins\": [\"$tree/src/opencode\"]"
      # The configuration as OpenCode resolves it, to show which keys it took.
      as_user env -C "$work" opencode debug config >"$results/config.txt" 2>&1 || echo "exit status $?" >>"$results/config.txt"
      ;;
    codex)
      npm_install @openai/codex >"$results/install.txt" 2>&1
      as_user codex --version >"$results/version.txt"
      { as_user codex --help; as_user codex exec --help; as_user codex plugin --help; } >"$results/help.txt" 2>&1
      put .codex/config.toml <<EOF
model = "fake-model"
model_provider = "fake"
check_for_update_on_startup = false

[model_providers.fake]
name = "Fake"
base_url = "$url/v1"
env_key = "FAKE_API_KEY"
wire_api = "responses"

[analytics]
enabled = false

[feedback]
enabled = false
EOF
      as_user CODEX_HOME="$home/.codex" codex plugin marketplace add "$tree" >>"$results/install.txt" 2>&1
      as_user CODEX_HOME="$home/.codex" codex plugin add cyber-simple-english@cyber-simple-english >>"$results/install.txt" 2>&1
      ;;
    gemini)
      npm_install @google/gemini-cli >"$results/install.txt" 2>&1
      as_user gemini --version >"$results/version.txt"
      # The help is a record of the release, and no check reads it. It runs beside the installation of the extension.
      { as_user gemini --help; as_user gemini extensions install --help; } >"$results/help.txt" 2>&1 &
      help=$!
      # The extension as the release workflow builds it. It holds the skill, so the skills installer does not run.
      as_user "$tree/tools/gemini-extension.sh" "$home/gemini-extension" >>"$results/install.txt" 2>&1
      # Gemini CLI asks if it can trust a local source, and --consent does not answer that question.
      echo y | as_user gemini extensions install "$home/gemini-extension" --consent >>"$results/install.txt" 2>&1
      put .gemini/settings.json <<EOF
{
  "security": {"auth": {"selectedType": "gemini-api-key"}},
  "privacy": {"usageStatisticsEnabled": false},
  "general": {"enableAutoUpdate": false, "enableAutoUpdateNotification": false}
}
EOF
      wait "$help"
      ;;
    copilot)
      npm_install @github/copilot >"$results/install.txt" 2>&1
      as_user copilot --version >"$results/version.txt"
      { as_user copilot --help; as_user copilot help hooks; as_user copilot help environment; as_user copilot plugin --help; } >"$results/help.txt" 2>&1
      # Copilot CLI reads the marketplace file of the Claude Code plugin. The plugin holds the skill, so the skills installer does not run.
      as_user copilot plugin marketplace add "$tree" >>"$results/install.txt" 2>&1
      as_user copilot plugin install cyber-simple-english@cyber-simple-english >>"$results/install.txt" 2>&1
      as_user copilot plugin list >>"$results/install.txt" 2>&1
      # modelId selects the tools. Copilot CLI gives a model of the Codex family apply_patch, and no create or edit tool.
      put .copilot/providers.json <<EOF
{"providers": [{"name": "fake", "type": "openai", "baseUrl": "$url/v1", "apiKey": "dummy"}],
 "models": [{"id": "fake-model", "provider": "fake"}, {"id": "fake-codex", "provider": "fake", "modelId": "gpt-5-codex"}]}
EOF
      ;;
    goose)
      as_user bash -c 'curl -fsSL https://github.com/aaif-goose/goose/releases/download/stable/download_cli.sh | CONFIGURE=false bash' \
        >"$results/install.txt" 2>&1
      as_user goose --version >"$results/version.txt"
      { as_user goose --help; as_user goose run --help; } >"$results/help.txt" 2>&1
      skills_add goose >>"$results/install.txt" 2>&1
      ;;
    agy)
      as_user bash -c 'curl -fsSL https://antigravity.google/cli/install.sh | bash' >"$results/install.txt" 2>&1
      as_user agy --version >"$results/version.txt"
      { as_user agy --help; as_user agy plugin --help; } >"$results/help.txt" 2>&1
      put .gemini/antigravity-cli/settings.json <<EOF
{"modelProvider": "gemini"}
EOF
      as_user agy plugin install "$tree" >>"$results/install.txt" 2>&1
      ;;
  esac
  # The terminal for the session in the terminal UI.
  [ -z "$tui" ] || command -v tmux >/dev/null || { apt-get -o DPkg::Lock::Timeout=600 update && apt-get -o DPkg::Lock::Timeout=600 install -y tmux; } >>"$results/install.txt" 2>&1
  find "$home" -path "$home/.npm" -prune -o -path "$home/.local/lib" -prune -o -print >"$results/home-files.txt"

  python3 "$tree/tests/agents/fake_model.py" --port "$port" --log "$log" --workdir "$work" &
  fake=$!
  for _ in $(seq 50); do curl -s -o /dev/null "$url/" && break; sleep 0.1; done

  uid=$(id -u "$user")
  nft -f - <<EOF
table inet cse_test {
  chain out {
    type filter hook output priority 0; policy accept;
    meta skuid $uid oifname != "lo" counter reject
  }
}
EOF
  # The probe of a vendor address fails behind the rule. A check reads the exit status in the file.
  runuser -u "$user" -- curl -sS --max-time 10 -o /dev/null https://api.anthropic.com >"$results/blocked.txt" 2>&1 \
    || echo "exit status $?" >>"$results/blocked.txt"
  # The counter after the probe; firewall.txt has it after the agent, so the difference is the agent's packets.
  nft list table inet cse_test >"$results/firewall-before.txt"
  : >"$log"

  # Codex: a first session with a prompt that names the skill. Codex then puts SKILL.md in the conversation
  # itself, and the fake model reads no file. The session shows that the prompt alone starts the checks.
  if [ "$agent" = codex ]; then
    mkdir "$results/named"
    codex_run "Use \$cyber-simple-english:cyber-simple-english. $prompt" \
      </dev/null >"$results/named/output.jsonl" 2>"$results/named/stderr.txt" || echo "exit status $?" >>"$results/named/stderr.txt"
    mv "$log" "$results/named/requests.jsonl"
    [ ! -e "$work/out.md" ] || mv "$work/out.md" "$results/named/out.md"
    : >"$log"
  fi

  # Gemini CLI: a first session with the checks off. Its fake model loads the skill and writes the same
  # file, so a quiet hook shows that the variable reaches the hooks of the extension.
  if [ "$agent" = gemini ]; then
    mkdir "$results/off"
    as_user GOOGLE_GEMINI_BASE_URL="$url" GEMINI_API_KEY=dummy CYBER_SIMPLE_ENGLISH_CHECKS=off \
      timeout 300 env -C "$work" gemini -p "$prompt" --yolo --skip-trust -m fake-model --output-format json \
      </dev/null >"$results/off/output.json" 2>"$results/off/stderr.txt" || echo "exit status $?" >>"$results/off/stderr.txt"
    mv "$log" "$results/off/requests.jsonl"
    [ ! -e "$work/out.md" ] || mv "$work/out.md" "$results/off/out.md"
    : >"$log"
  fi

  # Copilot CLI: a first session with a model of the Codex family. Its fake model loads the skill and
  # writes the same file with apply_patch, the only file tool that Copilot CLI gives to that model.
  if [ "$agent" = copilot ]; then
    mkdir "$results/patch"
    copilot_run fake-codex </dev/null >"$results/patch/output.jsonl" 2>"$results/patch/stderr.txt" || echo "exit status $?" >>"$results/patch/stderr.txt"
    mv "$log" "$results/patch/requests.jsonl"
    [ ! -e "$work/out.md" ] || mv "$work/out.md" "$results/patch/out.md"
    : >"$log"
  fi

  # OpenCode: a first session with the installation from a clone. The plugin adds the skill and the
  # session text, and the skills CLI and the "instructions" entry add them too. The session shows that
  # the model gets each of them one time. After it, only the package stays installed.
  if [ "$agent" = opencode ]; then
    mkdir "$results/clone"
    opencode_run fake-model </dev/null >"$results/clone/output.jsonl" 2>"$results/clone/stderr.txt" || echo "exit status $?" >>"$results/clone/stderr.txt"
    mv "$log" "$results/clone/requests.jsonl"
    [ ! -e "$work/out.md" ] || mv "$work/out.md" "$results/clone/out.md"
    [ ! -e "$work/sub.md" ] || mv "$work/sub.md" "$results/clone/sub.md"
    : >"$log"
    rm -r "$home/.agents/skills/cyber-simple-english"
    # The other sessions run on the configuration that "opencode plugin add" wrote.
    put .config/opencode/opencode.json <"$results/plugin-add.json"
    as_user timeout 60 opencode service restart >"$results/restart.txt" 2>&1
    # A session with a model of the GPT family. OpenCode gives that model the patch tool in place of write and edit.
    mkdir "$results/patch"
    opencode_run gpt-5-codex </dev/null >"$results/patch/output.jsonl" 2>"$results/patch/stderr.txt" || echo "exit status $?" >>"$results/patch/stderr.txt"
    mv "$log" "$results/patch/requests.jsonl"
    [ ! -e "$work/out.md" ] || mv "$work/out.md" "$results/patch/out.md"
    [ ! -e "$work/sub.md" ] || mv "$work/sub.md" "$results/patch/sub.md"
    : >"$log"
  fi

  set +e
  case $agent in
    claude)
      as_user ANTHROPIC_BASE_URL="$url" ANTHROPIC_AUTH_TOKEN=dummy \
        CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1 CLAUDE_CODE_DISABLE_OFFICIAL_MARKETPLACE_AUTOINSTALL=1 \
        timeout 300 env -C "$work" claude -p "$prompt" --output-format stream-json --verbose --permission-mode acceptEdits
      ;;
    opencode)
      opencode_run fake-model
      ;;
    codex)
      codex_run "$prompt"
      ;;
    gemini)
      as_user GOOGLE_GEMINI_BASE_URL="$url" GEMINI_API_KEY=dummy \
        timeout 300 env -C "$work" gemini -p "$prompt" --yolo --skip-trust -m fake-model --output-format json
      ;;
    copilot)
      copilot_run fake-model
      ;;
    goose)
      as_user GOOSE_PROVIDER=openai GOOSE_MODEL=fake-model OPENAI_API_KEY=dummy OPENAI_HOST="$url" \
        GOOSE_DISABLE_KEYRING=1 GOOSE_TELEMETRY_OFF=1 GOOSE_DISABLE_SESSION_NAMING=1 \
        timeout 300 env -C "$work" goose run --no-session -q -t "$prompt"
      ;;
    agy)
      as_user GOOGLE_GEMINI_BASE_URL="$url" GEMINI_API_KEY=dummy \
        timeout 300 env -C "$work" agy -p "$prompt" --dangerously-skip-permissions --output-format json --print-timeout 5m
      ;;
  esac </dev/null >"$results/output.jsonl" 2>"$results/stderr.txt"
  echo $? >"$results/exit-code.txt"
  set -e
  # The session in the terminal UI. screen.txt holds what the user sees.
  if [ -n "$tui" ]; then
    as_user tmux new-session -d -s cse -x 200 -y 50 -c "$work" "env $tui $(printf %q "$prompt")" \; \
      set-option -t cse remain-on-exit on
    for _ in $(seq 60); do
      sleep 0.5
      as_user tmux capture-pane -p -J -S - -t cse >"$results/screen.txt"
      ! has "cyber-simple-english reply check" "$results/screen.txt" || break
    done
    as_user tmux kill-server
  fi
  nft list table inet cse_test >"$results/firewall.txt"
  cp -a "$work" "$results/work"
  [ ! -d "$home/.local/state" ] || cp -a "$home/.local/state" "$results/state"
  [ ! -d "$home/.local/share/opencode/log" ] || cp -a "$home/.local/share/opencode/log" "$results/log"
  [ ! -d "$home/.copilot/plugin-data" ] || cp -a "$home/.copilot/plugin-data" "$results/plugin-data"
  [ ! -d "$home/.gemini/antigravity-cli/plugin_data" ] || cp -a "$home/.gemini/antigravity-cli/plugin_data" "$results/plugin-data"
fi

check "a vendor address is unreachable for the test user" has "exit status " "$results/blocked.txt"
check "the agent exited with status 0" test "$(cat "$results/exit-code.txt")" = 0
check "out.md exists" test -s "$results/work/out.md"
case $agent in
  claude)
    # The fake model loads the skill before the write. The file check and the Stop check run only after that.
    check "the term table reaches the model when the skill loads" after_tool_result "CYBERSECURITY TERM TABLE, part 1 of"
    check "the lint finding reaches the model with or after the write's tool result" after_tool_result "cyber-simple-english: out.md has"
    check "the init event lists the plugin with no plugin errors" python3 -c '
import json, sys
init = next(e for e in map(json.loads, open(sys.argv[1])) if e.get("type") == "system" and e.get("subtype") == "init")
names = [p.get("name") for p in init.get("plugins", [])]
sys.exit(0 if "cyber-simple-english" in names and not init.get("plugin_errors") else 1)' "$results/output.jsonl"
    check "the SessionStart text reached the model" \
      in_request system "The cyber-simple-english skill is installed." "it loads the skill with the Skill tool"
    check "no request carries the rule block" not in_request any "$rule_block"
    # Claude Code lists a skill by its name and its description. The Skill call of the fake model holds only the name.
    check "the skill is listed in a request" in_request any "- cyber-simple-english:cyber-simple-english: $skill_desc"
    check "the Stop hook message is in the output" has "cyber-simple-english reply check" "$results/output.jsonl"
    ;;
  opencode)
    check "opencode plugin add put the package in the configuration" python3 -c '
import json, sys
sys.exit(0 if sys.argv[2] in json.load(open(sys.argv[1])).get("plugins", []) else 1)' "$results/plugin-add.json" "$package"
    # Only the package is installed, so the text and the skill come from the plugin.
    check "the session text of the plugin reached the system prompt" in_request system "$note"
    check "a request carries the session text one time" once "The cyber-simple-english skill is installed."
    check "no request carries the rule block" not in_request any "$rule_block"
    # OpenCode lists a skill by its ID, its name and its description.
    check "the skill of the plugin is listed in a request" in_request system "<id>cyber-simple-english</id>" "$skill_desc"
    check "a request lists the skill one time" once "<id>cyber-simple-english</id>"
    # The result of the skill tool lists the files of the skill, so the agent can read the term table.
    check "the skill tool names the term table" in_request tool "/skills/cyber-simple-english/references/cyber-terms.md</file>"
    # Only the package is installed. OpenCode chooses the directory of the package, so the check names only the other place.
    check "the term table is not in a copy of the skills CLI" \
      not in_request tool "/.agents/skills/cyber-simple-english/references/cyber-terms.md</file>"
    check "with the installation from a clone, a request carries the session text one time" clone once "The cyber-simple-english skill is installed."
    check "with the installation from a clone, a request lists the skill one time" clone once "<id>cyber-simple-english</id>"
    # The install guide says that OpenCode uses the copy of the skills CLI before the copy in the plugin.
    check "with the installation from a clone, the skill tool names the term table in the copy of the skills CLI" \
      clone in_request tool "/.agents/skills/cyber-simple-english/references/cyber-terms.md</file>"
    check "with the installation from a clone, the lint finding reaches the model" \
      clone in_request tool "cyber-simple-english: out.md has" "The agent corrects these findings only in the text that the agent wrote."
    # The fake model loads the skill with the skill tool before the write. The file check runs only after that.
    check "the skill call left a mark for the session" test -f "$(opencode_mark "$results/output.jsonl")"
    # The plugin appends the report to the result of the tool.
    check "the lint finding reaches the model in the tool result of the write call" \
      in_request tool "cyber-simple-english: out.md has" "The agent corrects these findings only in the text that the agent wrote."
    # The fake model then adds one line with the edit tool. The other line of the file has the word "leverage".
    check "after the edit, the finding covers only the new text" \
      tool_result_without "cyber-simple-english: the new text in out.md has 1 STE violations" "leverage"
    # The fake model then starts a subagent. The subagent runs in a child session, loads no skill there and writes sub.md.
    check "the subagent wrote sub.md" test -s "$results/work/sub.md"
    check "the lint finding reaches the subagent in the tool result of its write call" \
      in_request tool "cyber-simple-english: sub.md has" "The agent corrects these findings only in the text that the agent wrote."
    # The fake model prefers write. A patch call shows that OpenCode did not offer write to that model.
    check "with a model of the GPT family, the agent wrote out.md with the patch tool in a session that has a mark" \
      test -s "$results/patch/out.md" -a -f "$(opencode_mark "$results/patch/output.jsonl")"
    check "the lint finding reaches that model in the tool result of the patch call" \
      patched result_of patch "cyber-simple-english: out.md has" "The agent corrects these findings only in the text that the agent wrote."
    check "in that session, the lint finding reaches the subagent in the tool result of its patch call" \
      patched result_of patch "cyber-simple-english: sub.md has" "The agent corrects these findings only in the text that the agent wrote."
    # The part of the plugin for the terminal UI shows the message as a toast.
    check "the message of the reply check is on the screen of the terminal UI" has "cyber-simple-english reply check: " "$results/screen.txt"
    # A message that goes to the model is in a request.
    check "the reply check sends nothing to the model" not in_request any "cyber-simple-english reply check"
    ;;
  codex)
    # The fake model changes to the skill directory and reads SKILL.md there before the patch. The file check and
    # the Stop check run only after that.
    # Codex sends a PostToolUse finding as a developer message, next to the tool result of the patch.
    check "the lint finding reaches the model as developer context" \
      in_request developer "cyber-simple-english: out.md has" "The agent corrects these findings only in the text that the agent wrote."
    check "the SessionStart text reached the model as developer context" \
      in_request developer "The cyber-simple-english skill is installed." "/skills/cyber-simple-english: SKILL.md, then references/cyber-terms.md."
    check "no request carries the rule block" not in_request any "$rule_block"
    # Codex lists a skill by its name and the path of its SKILL.md, with no description.
    check "the skill is listed in a request" \
      in_request developer "- cyber-simple-english:cyber-simple-english: (file: " "/skills/cyber-simple-english/SKILL.md)"
    check "the Stop hook message is on the screen of the terminal UI" has "cyber-simple-english reply check" "$results/screen.txt"
    # Codex gives SKILL.md in a message of its own, with the name and the path of the skill. No shell command reads the file.
    check "with a prompt that names the skill, the agent wrote out.md" test -s "$results/named/out.md"
    check "in that session, Codex gives SKILL.md to the model in a message" \
      named in_request user "<name>cyber-simple-english:cyber-simple-english</name>" "# Cyber Simple English"
    check "in that session, no shell command reads the skill" named not in_request any "cat SKILL.md"
    check "in that session, the lint finding reaches the model as developer context" \
      named in_request developer "cyber-simple-english: out.md has" "The agent corrects these findings only in the text that the agent wrote."
    ;;
  gemini)
    # Gemini CLI puts the context file of an extension in the first user message of the session.
    check "the text of the context file reaches the model as extension context" \
      in_request user "<extension_context>" "/.gemini/extensions/cyber-simple-english/GEMINI.md ---" \
      "The cyber-simple-english skill is installed." "it loads the skill with the activate_skill tool."
    check "no request carries the rule block" not in_request any "$rule_block"
    # Gemini CLI lists a skill by its name, its description and the path of its SKILL.md.
    check "the skill of the extension is listed in the system prompt" \
      in_request system "$skill_desc" "/.gemini/extensions/cyber-simple-english/skills/cyber-simple-english/SKILL.md"
    # The fake model loads the skill with activate_skill before the write. The file check runs only after that.
    check "the activate_skill call left a mark for the session" test -f "$(gemini_mark "$results/output.jsonl")"
    # Gemini CLI appends the context of an AfterTool hook to the result of the tool.
    check "the lint finding reaches the model in the write's tool result" after_tool_result "<hook_context>cyber-simple-english: out.md has"
    check "the finding ends with the closing line of the report" \
      in_request user "cyber-simple-english: out.md has" "The agent corrects these findings only in the text that the agent wrote.</hook_context>"
    check "with CYBER_SIMPLE_ENGLISH_CHECKS=off, the agent wrote out.md in a session that has a mark" \
      test -s "$results/off/out.md" -a -f "$(gemini_mark "$results/off/output.json")"
    check "with CYBER_SIMPLE_ENGLISH_CHECKS=off, no request carries a finding" off not in_request any "cyber-simple-english: out.md has"
    check "the message of the reply check is on the screen of the terminal UI" has "cyber-simple-english reply check: " "$results/screen.txt"
    check "gemini -p prints the message of the reply check to standard error" \
      has "Hook system message: cyber-simple-english reply check: " "$results/stderr.txt"
    # A retry turn sends the reason of the hook to the model as a new prompt.
    check "the reply check starts no retry turn" not in_request any "cyber-simple-english reply check"
    ;;
  copilot)
    # Copilot CLI puts the text of a sessionStart hook in a user message of its own, before the prompt.
    check "the sessionStart text reached the model" \
      in_request user "The cyber-simple-english skill is installed." "it loads the skill with the skill tool."
    check "no request carries the rule block" not in_request any "$rule_block"
    check "the skill of the plugin is listed in the system prompt" in_request system "<name>cyber-simple-english</name>" "$skill_desc"
    # The fake model loads the skill with the skill tool before the write. The file check runs only after that.
    check "the skill call left a mark for the session" test -f "$(copilot_mark "$results/output.jsonl")"
    # Copilot CLI appends the context of a postToolUse hook to the result of the tool.
    check "the lint finding reaches the model in the tool result of the create call" \
      in_request tool "cyber-simple-english: out.md has" "The agent corrects these findings only in the text that the agent wrote."
    check "with a model of the Codex family, the agent wrote out.md with apply_patch in a session that has a mark" \
      test -s "$results/patch/out.md" -a -f "$(copilot_mark "$results/patch/output.jsonl")"
    # The fake model prefers create. An apply_patch call shows that Copilot CLI did not offer create to that model.
    check "in that session, the agent called apply_patch" patched result_of apply_patch
    check "the lint finding reaches that model in the tool result of the apply_patch call" \
      patched result_of apply_patch "cyber-simple-english: out.md has" "The agent corrects these findings only in the text that the agent wrote."
    ;;
  goose)
    check "the skill name and description are in the system prompt" in_request system "cyber-simple-english" "$skill_desc"
    ;;
  agy)
    check "the text of rules/AGENTS.md is in the system prompt" in_request system "$note"
    check "no request carries the rule block" not in_request any "$rule_block"
    check "the term table is a conditional rule, by its path and description" \
      in_request system "/rules/cyber-terms.md: The cybersecurity term table. Read it before you write or check security text."
    # Antigravity lists a skill by its name, the path of its SKILL.md and its description.
    check "the skill is listed in a request" in_request system "/skills/cyber-simple-english/SKILL.md): $skill_desc"
    # The fake model reads SKILL.md at the path in that list before the write. The file check runs only after that.
    check "the read of SKILL.md left a mark for the session" test -f "$(agy_mark "$results/output.jsonl")"
    # The PostToolUse hook returns the result of the tool with the report after it.
    check "the lint finding reaches the model in the write's tool result, after the result of the tool" \
      after_result_text "cyber-simple-english: out.md has"
    # Antigravity gives a tool result the role "model".
    check "the finding ends with the closing line of the report" \
      in_request model "cyber-simple-english: out.md has" "The agent corrects these findings only in the text that the agent wrote."
    ;;
esac

echo "$( [ $fails = 0 ] && echo PASS || echo FAIL ) $agent" | tee -a "$assertions"
finished=1
exit $fails
