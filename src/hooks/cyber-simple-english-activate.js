#!/usr/bin/env node

const fs = require('node:fs');
const path = require('node:path');

// SessionStart hook of the Claude Code and Codex plugins. It says that the skill
// is installed and when the agent loads it. The rules arrive with the skill. In
// Claude Code, the hook also sends the term table when the skill loads (see
// "--cyber" below). In both, it marks the session where the skill loads (see
// "--skill-read" and "--skill-named" for Codex). The Gemini CLI extension has its session text in a
// context file, and its AfterTool hook marks the session with "--skill-activated".
// The Copilot CLI plugin gets its session text with "--copilot", and its
// postToolUse hook marks the session with "--copilot-skill".
// The PostToolUse hook of the Antigravity plugin marks the session with
// "--antigravity-skill". The OpenCode plugin (src/opencode) runs in the OpenCode
// server. It imports this file and calls recordSession() when the skill loads.
//
// Codex skips a hook that the user did not trust, with no warning. An unattended
// run with no interactive start needs `codex exec --dangerously-bypass-hook-trust`.
// A change to the hook needs a new trust review.
// Antigravity and OpenCode get the same sentences from rules/AGENTS.md, and
// evals/check_numbers.py compares the two texts. Antigravity CLI 1.5.22 and
// later gives the result of a tool to a PostToolUse hook, and the hook can return
// a new result. lint_hook.py returns the result of the tool with its report after it.
//
// Claude Code caps hook stdout at 10,000 characters. Anything above that is
// written to a file and replaced by a preview, which defeats the hook.
const MAX_CHARS = 9500;

const ABOUT = 'The cyber-simple-english skill is installed. It holds the writing rules for cybersecurity documentation and training material, and for the chat replies in that work. The rules do not apply to other work unless the user asks for this style.';

function candidates(pluginRoot, hookDirectory, relative) {
  const roots = [];
  if (pluginRoot) {
    roots.push(pluginRoot);
  }
  roots.push(path.join(hookDirectory, '..', '..'), path.join(hookDirectory, '..'));
  return roots.map((root) => path.join(root, ...relative));
}

// The text goes into each session of each project, so it stays short. Claude
// Code loads the skill with the Skill tool and gets the term table from the
// "--cyber" commands. Codex has neither, and its model cannot resolve a path "in
// this plugin", so it gets the absolute path of the skill directory.
function sessionText(claude, pluginRoot, hookDirectory) {
  if (claude) {
    return `${ABOUT} Before the agent writes, rewrites, or checks security text, it loads the skill with the Skill tool. When the skill loads, the agent also gets the cybersecurity term table.`;
  }
  const found = candidates(pluginRoot, hookDirectory, ['skills', 'cyber-simple-english']).find((dir) => fs.existsSync(path.join(dir, 'SKILL.md')));
  if (!found) {
    return '';
  }
  return `${ABOUT} Before the agent writes, rewrites, or checks security text, it reads two files in ${path.resolve(found)}: SKILL.md, then references/cyber-terms.md.`;
}

// Copilot CLI loads the skill with its skill tool. It reads the text of a
// sessionStart hook from the additionalContext field, not from plain stdout.
const COPILOT_TEXT = `${ABOUT} Before the agent writes, rewrites, or checks security text, it loads the skill with the skill tool.`;

// Claude Code does not let the model read a file inside an installed plugin
// without a permission prompt, and it denies the read in an unattended run. So
// the hook sends the cyber term table itself, when the skill loads: on
// PostToolUse of the Skill tool, and on UserPromptExpansion when the user types
// the skill command. The cap applies to each hook command, and the table is
// larger than one cap, so the table goes out in parts: "--cyber 1" sends part
// 1, "--cyber 2" sends part 2, and so on. A part holds whole sections only. A
// command for a part that does not exist, or for another skill, prints nothing.
const CYBER_PARTS = 4; // the number of "--cyber" commands for each event in .claude-plugin/plugin.json

function cyberParts(text) {
  const parts = [];
  for (const section of text.split(/\n(?=## )/)) {
    const last = parts.length - 1;
    if (last >= 0 && parts[last].length + section.length + 1 <= MAX_CHARS - 200) {
      parts[last] += `\n${section}`;
    } else {
      parts.push(section);
    }
  }
  return parts;
}

function cyberPart(pluginRoot, hookDirectory, number) {
  const relative = ['skills', 'cyber-simple-english', 'references', 'cyber-terms.md'];
  const parts = cyberParts(readFirstFile(candidates(pluginRoot, hookDirectory, relative)).trim());
  const part = parts[number - 1];
  if (!part) {
    return '';
  }
  return `CYBERSECURITY TERM TABLE, part ${number} of ${parts.length}. Apply it when you write or check security text. You have the full table in these parts. Do not read the file.\n\n${part}`;
}

// The event when it loads this skill, or null. The Skill tool names the skill
// in tool_input.skill, a typed command in command_name.
function skillEvent(input) {
  try {
    const event = JSON.parse(input);
    const name = (event.tool_input && event.tool_input.skill) || event.command_name || '';
    return /(^|[/:])cyber-simple-english$/.test(name) ? event : null;
  } catch (error) {
    // No stdin or not an event.
    return null;
  }
}

// Plain stdout does not reach the model on PostToolUse, so the part goes out
// as additionalContext.
function cyberEvent(input, part) {
  const event = skillEvent(input);
  return event && part ? JSON.stringify({ hookSpecificOutput: { hookEventName: event.hook_event_name, additionalContext: part } }) : '';
}

// Codex has no Skill tool. Its agent loads the skill when a shell command reads
// SKILL.md, and PostToolUse gives the output of that command in tool_response.
// The front matter of SKILL.md names the skill. Thus each form of the read counts,
// and a read that failed or a read of another skill does not. nl and cat -n put a
// line number before each line.
// ponytail: a read that shows no front matter, such as the last lines only, makes no mark. Test tool_input.command too if that matters.
function skillRead(input) {
  try {
    const event = JSON.parse(input);
    return typeof event.tool_response === 'string' && /^\s*(\d+\s+)?name: cyber-simple-english\s*$/m.test(event.tool_response) ? event : null;
  } catch (error) {
    // No stdin or not an event.
    return null;
  }
}

// When a prompt names the skill with "$", Codex puts SKILL.md in the conversation
// itself and runs no shell command. UserPromptSubmit gives the prompt. Codex names
// the skill of a plugin "cyber-simple-english:cyber-simple-english".
function skillNamed(input) {
  try {
    const event = JSON.parse(input);
    return /(^|[^\w$])\$(cyber-simple-english:)?cyber-simple-english(?![\w-]|:\w)/.test(event.prompt) ? event : null;
  } catch (error) {
    // No stdin or not an event.
    return null;
  }
}

// Gemini CLI loads the skill with the activate_skill tool. AfterTool gives the
// name of the skill in tool_input.name, and tool_response.error when the tool failed.
function skillActivated(input) {
  try {
    const event = JSON.parse(input);
    const loaded = event.tool_name === 'activate_skill' && !(event.tool_response || {}).error;
    return loaded && /(^|[/:])cyber-simple-english$/.test(event.tool_input.name) ? event : null;
  } catch (error) {
    // No stdin or not an event.
    return null;
  }
}

// Copilot CLI loads the skill with its skill tool. postToolUse runs after a tool
// that succeeded. It gives the name of the skill in toolArgs.skill and the session in sessionId.
function copilotSkill(input) {
  try {
    const event = JSON.parse(input);
    const loaded = event.toolName === 'skill' && /(^|[/:])cyber-simple-english$/.test(event.toolArgs.skill);
    return loaded ? { session_id: event.sessionId } : null;
  } catch (error) {
    // No stdin or not an event.
    return null;
  }
}

// Antigravity has no skill tool. Its agent loads the skill when read_file reads
// SKILL.md of this skill. PostToolUse gives the path in toolCall.args.Path, and
// a message in error when the tool failed. A subagent marks the session of its
// top-level conversation, which is in rootConversationId.
function antigravitySkill(input) {
  try {
    const event = JSON.parse(input);
    const loaded = event.toolCall.name === 'read_file' && !event.error && /(^|[\\/])cyber-simple-english[\\/]SKILL\.md$/.test(event.toolCall.args.Path);
    return loaded ? { session_id: event.rootConversationId || event.conversationId } : null;
  } catch (error) {
    // No stdin or not an event.
    return null;
  }
}

// The file check and the reply check (lint_hook.py) run only in a session where
// the skill loaded. The mark is an empty file with the name of the session id,
// in the plugin's data directory, which Claude Code keeps across a resume and a
// plugin update. Codex gives its own data directory under the same name, and the
// hook commands of the Gemini CLI extension set the name to a directory in the
// home directory of the user. Copilot CLI gives the data directory of the plugin
// under the same name. Antigravity gives the data directory of the plugin as
// PLUGIN_DATA, and the hook commands of the plugin pass it on under the name
// above. The OpenCode plugin gets no data directory, and it uses the directory of
// the Gemini CLI extension. A mark that no skill load renewed for SESSION_DAYS
// goes, so the directory stays small. On an error there is no mark, and the
// checks stay off.
const SESSION_DAYS = 30;

function recordSession(dataDirectory, event) {
  const id = event && event.session_id;
  if (!dataDirectory || typeof id !== 'string' || !/^[\w-]+$/.test(id)) {
    return;
  }
  const directory = path.join(dataDirectory, 'sessions');
  try {
    fs.mkdirSync(directory, { recursive: true });
    fs.writeFileSync(path.join(directory, id), '');
    const oldest = Date.now() - SESSION_DAYS * 24 * 60 * 60 * 1000;
    for (const name of fs.readdirSync(directory)) {
      const file = path.join(directory, name);
      try {
        if (fs.statSync(file).mtimeMs < oldest) {
          fs.unlinkSync(file);
        }
      } catch (error) {
        // This entry stays. The cleanup goes on with the next entry.
      }
    }
  } catch (error) {
    // The hook stays quiet. Without a mark, the checks stay off.
  }
}

function readFirstFile(list) {
  for (const candidate of list) {
    try {
      return fs.readFileSync(candidate, 'utf8');
    } catch (error) {
      // Missing, unreadable, or a directory: try the next candidate.
    }
  }
  return '';
}

function main() {
  const pluginRoot = process.env.PLUGIN_ROOT || process.env.CLAUDE_PLUGIN_ROOT;
  const args = process.argv.slice(2);
  if (args[0] === '--cyber') {
    // File descriptor 0 is stdin, which holds the hook event.
    const input = readFirstFile([0]);
    const number = Number(args[1]);
    if (number === 1) {
      // The commands of one event run at the same time. Only this one makes the mark.
      recordSession(process.env.CLAUDE_PLUGIN_DATA, skillEvent(input));
    }
    process.stdout.write(cyberEvent(input, cyberPart(pluginRoot, __dirname, number)));
    return;
  }
  if (args[0] === '--skill-read') {
    recordSession(process.env.CLAUDE_PLUGIN_DATA, skillRead(readFirstFile([0])));
    return;
  }
  if (args[0] === '--skill-named') {
    recordSession(process.env.CLAUDE_PLUGIN_DATA, skillNamed(readFirstFile([0])));
    return;
  }
  if (args[0] === '--skill-activated') {
    recordSession(process.env.CLAUDE_PLUGIN_DATA, skillActivated(readFirstFile([0])));
    return;
  }
  if (args[0] === '--copilot-skill') {
    recordSession(process.env.CLAUDE_PLUGIN_DATA, copilotSkill(readFirstFile([0])));
    return;
  }
  if (args[0] === '--antigravity-skill') {
    recordSession(process.env.CLAUDE_PLUGIN_DATA, antigravitySkill(readFirstFile([0])));
    return;
  }
  if (args[0] === '--copilot') {
    process.stdout.write(JSON.stringify({ additionalContext: COPILOT_TEXT }));
    return;
  }
  process.stdout.write(sessionText(args.includes('--skill-pointer'), pluginRoot, __dirname));
}

if (require.main === module) {
  main();
}

module.exports = {
  MAX_CHARS,
  CYBER_PARTS,
  antigravitySkill,
  copilotSkill,
  cyberEvent,
  cyberPart,
  cyberParts,
  readFirstFile,
  recordSession,
  sessionText,
  skillActivated,
  skillNamed,
  skillRead,
};
