// OpenCode plugin for Cyber Simple English, for the plugin API of OpenCode 2.
//
// Add the absolute path of this directory to the "plugins" array of opencode.json.
// OpenCode loads index.js from the directory in its server, and tui.js in the
// terminal UI. This server part does what two hooks do in Claude Code:
// - It marks the session where the skill tool loads the skill.
// - After a write or an edit of a Markdown file in such a session, it runs the file
//   check (lint_hook.py) and adds the report to the tool result. The check is advisory.
// tui.js runs the reply check.
//
// The session text and the skill do not come from this plugin: see "OpenCode" in
// docs/agent-integrations.md.

import { spawnSync } from 'node:child_process';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url));
const SKILL = 'cyber-simple-english';
// OpenCode gives a plugin no data directory. The session marks go to the directory that the Gemini CLI extension uses.
const dataDirectory = () => path.join(os.homedir(), '.local', 'state', SKILL);

// A hook of OpenCode must not break a tool call or a model request.
const quiet = (callback) => (event) => {
  try {
    return callback(event);
  } catch (error) {
    // The plugin stays quiet.
    return undefined;
  }
};

// lint_hook.py reads a hook event of Claude Code, so the plugin sends one. It looks for the session mark in the data directory.
function hook(event) {
  const env = { ...process.env, CLAUDE_PLUGIN_DATA: dataDirectory() };
  return spawnSync('python3', [path.join(here, '..', 'hooks', 'lint_hook.py')], { input: JSON.stringify(event), encoding: 'utf8', timeout: 10000, env });
}

// The PostToolUse event of Claude Code for an execute.after event: write is a Write, and edit is an Edit.
// null for another tool, for a tool that failed, and for a file that is not Markdown.
export function fileEvent(event, cwd) {
  const input = event.input || {};
  if (event.status !== 'completed' || typeof input.path !== 'string' || !input.path.endsWith('.md')) {
    return null;
  }
  let toolInput = null;
  if (event.tool === 'write') {
    toolInput = { file_path: input.path };
  } else if (event.tool === 'edit') {
    toolInput = { file_path: input.path, old_string: input.oldString, new_string: input.newString };
  }
  // A relative path resolves from the session directory, not from a directory the agent changed to.
  return toolInput && { hook_event_name: 'PostToolUse', session_id: event.sessionID, cwd, tool_input: toolInput };
}

export function fileCheck(event, cwd) {
  const input = fileEvent(event, cwd);
  if (!input) {
    return '';
  }
  const run = hook(input);
  return run.status === 2 ? run.stderr.trim() : '';
}

// The message of the reply check for the final reply of a turn, or ''. tui.js shows it.
export function replyCheck(sessionID, reply) {
  const run = hook({ hook_event_name: 'Stop', session_id: sessionID, last_assistant_message: reply });
  try {
    return JSON.parse(run.stdout).systemMessage || '';
  } catch (error) {
    // No message: the reply is clean, the checks are off, or python3 is missing.
    return '';
  }
}

// True when the skill tool loaded this skill. An MCP server gives the ID a prefix.
export function skillLoaded(event) {
  return event.tool === 'skill' && event.status === 'completed' && /(^|[/:])cyber-simple-english$/.test((event.input || {}).id);
}

async function setup(context) {
  // The hook script is a CommonJS module, and the terminal UI of OpenCode cannot load it. tui.js imports this file, so the import is here and not at the top.
  const { default: activate } = await import('../hooks/cyber-simple-english-activate.js');
  await context.tool.hook('execute.after', quiet((event) => {
    if (skillLoaded(event)) {
      activate.recordSession(dataDirectory(), { session_id: event.sessionID });
    }
    const report = fileCheck(event, context.location.directory);
    if (report) {
      const content = typeof event.result.content === 'string' ? [{ type: 'text', text: event.result.content }] : [...(event.result.content || [])];
      event.result = { ...event.result, content: [...content, { type: 'text', text: report }] };
    }
  }));
}

export default { id: SKILL, setup };
