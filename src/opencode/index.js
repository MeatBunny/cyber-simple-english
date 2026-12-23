// OpenCode plugin for Cyber Simple English, for the plugin API of OpenCode 2.
//
// "opencode plugin add" installs the repository as a package. The package.json in the
// root of the repository names this file as the server part and tui.js as the part for
// the terminal UI. If the "plugins" array of opencode.json holds the absolute path of
// this directory, OpenCode loads the two files by their names.
// This server part does what the hooks and the plugin files do in Claude Code:
// - It registers the skill of this repository.
// - It adds the session text (rules/AGENTS.md) to the system instructions of each request.
// - It marks the session where the skill tool loads the skill.
// - After a write, an edit or a patch of a Markdown file in such a session, it runs the
//   file check (lint_hook.py) and adds the report to the tool result. The check is advisory.
// - A subagent runs in a child session. It gets the mark and the check of the session
//   that the user started.
// tui.js runs the reply check.

import { spawnSync } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url));
const root = path.join(here, '..', '..');
const SKILL = 'cyber-simple-english';
// The first sentence of each session text.
const INSTALLED = 'The cyber-simple-english skill is installed.';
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
// A model of the GPT family gets the patch tool in place of the two. Its patch has the format of Codex and
// names the files, so patch is an apply_patch of Codex.
// null for another tool, for a tool that failed, and for a file that is not Markdown.
export function fileEvent(event, cwd) {
  const input = event.input || {};
  if (event.status === 'completed' && event.tool === 'patch' && typeof input.patchText === 'string') {
    return { hook_event_name: 'PostToolUse', session_id: event.sessionID, cwd, tool_name: 'apply_patch', tool_input: { command: input.patchText } };
  }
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
  if (input.tool_name === 'apply_patch') {
    // For a patch, the hook prints the report as JSON, in the form that Codex reads.
    try {
      return JSON.parse(run.stdout).hookSpecificOutput.additionalContext;
    } catch (error) {
      // No report.
      return '';
    }
  }
  return run.status === 2 ? run.stderr.trim() : '';
}

// The session that the user started. A subagent runs in a child session, and session.get() gives its parent.
// ponytail: follows at most 10 parents. Raise the number if OpenCode nests subagents deeper.
export async function topSession(context, sessionID) {
  try {
    let id = sessionID;
    for (let depth = 0; depth < 10; depth += 1) {
      const { parentID } = await context.session.get({ sessionID: id });
      if (!parentID) {
        break;
      }
      id = parentID;
    }
    return id;
  } catch (error) {
    // No session data: the event keeps its own session.
    return sessionID;
  }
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

// The skill of this repository, in the form that the skill editor of OpenCode takes.
// ponytail: this reads only the front matter of this SKILL.md, with the description in a "|" block. Use a YAML parser if that form changes.
export function skillInfo(file = path.join(root, 'skills', SKILL, 'SKILL.md')) {
  const [, front, content] = fs.readFileSync(file, 'utf8').match(/^---\n([\s\S]*?)\n---\n([\s\S]*)$/);
  const description = front.match(/^description: \|\n((?: {2}.*\n?)+)/m)[1].replace(/^ {2}/gm, '').trim();
  return { id: SKILL, name: SKILL, description, path: file, content: content.trim() };
}

// Adds the session text to the system instructions of a request. An "instructions" entry
// of opencode.json can load the same text, and then the request already holds it.
export function addText(system, text) {
  if (!system.some((part) => String(part.text).includes(INSTALLED))) {
    system.push({ type: 'text', text });
  }
}

// One part of the setup. A part that fails must not stop the other parts, and OpenCode gets no error.
async function part(callback) {
  try {
    await callback();
  } catch (error) {
    // The plugin stays quiet.
  }
}

async function setup(context) {
  const skill = quiet(skillInfo)();
  if (skill) {
    // A skill directory, such as ~/.agents/skills, can hold the skill too. OpenCode lists one skill for one ID.
    await part(() => context.skill.transform((editor) => editor.add(skill)));
  }
  const text = quiet(() => fs.readFileSync(path.join(root, 'rules', 'AGENTS.md'), 'utf8').trim())();
  if (text) {
    await part(() => context.session.hook('context', quiet((event) => addText(event.system, text))));
  }
  await part(() => afterTool(context));
}

// Registers the hook that marks the session and runs the file check.
async function afterTool(context) {
  // The hook script is a CommonJS module, and the terminal UI of OpenCode cannot load it. tui.js imports this file, so the import is here and not at the top.
  const { default: activate } = await import('../hooks/cyber-simple-english-activate.js');
  await context.tool.hook('execute.after', async (event) => {
    try {
      const loaded = skillLoaded(event);
      if (!loaded && !fileEvent(event, context.location.directory)) {
        return;
      }
      const sessionID = await topSession(context, event.sessionID);
      if (loaded) {
        activate.recordSession(dataDirectory(), { session_id: sessionID });
      }
      const report = fileCheck({ ...event, sessionID }, context.location.directory);
      if (report) {
        const content = typeof event.result.content === 'string' ? [{ type: 'text', text: event.result.content }] : [...(event.result.content || [])];
        event.result = { ...event.result, content: [...content, { type: 'text', text: report }] };
      }
    } catch (error) {
      // The plugin stays quiet.
    }
  });
}

export default { id: SKILL, setup };
