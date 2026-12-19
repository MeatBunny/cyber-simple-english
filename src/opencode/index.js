// OpenCode plugin for Cyber Simple English, for the plugin API of OpenCode 2.
//
// Add the absolute path of this directory to the "plugins" array of opencode.json.
// OpenCode loads index.js from the directory. After a write or an edit of a
// Markdown file, the plugin runs the same file check as the Claude Code hook
// (lint_hook.py) and adds the hits to the tool result. The check is advisory.
//
// The rules and the skill do not come from this plugin: see "OpenCode" in
// docs/agent-integrations.md. OpenCode has no check of the chat reply.

import { spawnSync } from 'node:child_process';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url));
const FILE_TOOLS = new Set(['write', 'edit']);

// The file check reads a Claude Code PostToolUse event, so the plugin sends one.
// The check looks for a mark that only Claude Code makes when the skill loads.
// A tool event of OpenCode names no session, so the plugin turns the check on
// for every session, unless the user set the variable.
export function fileCheck(filePath, cwd) {
  if (typeof filePath !== 'string' || !filePath.endsWith('.md')) {
    return '';
  }
  const event = { hook_event_name: 'PostToolUse', tool_input: { file_path: filePath }, cwd };
  const env = { ...process.env, CYBER_SIMPLE_ENGLISH_CHECKS: process.env.CYBER_SIMPLE_ENGLISH_CHECKS || 'on' };
  const run = spawnSync('python3', [path.join(here, '..', 'hooks', 'lint_hook.py')], { input: JSON.stringify(event), encoding: 'utf8', timeout: 10000, env });
  return run.status === 2 ? run.stderr.trim() : '';
}

async function setup(context) {
  await context.tool.hook('execute.after', (event) => {
    if (event.status !== 'completed' || !FILE_TOOLS.has(event.tool)) {
      return;
    }
    // A relative path resolves from the session directory, not from a directory the agent changed to.
    const hits = fileCheck(event.input && event.input.path, context.location.directory);
    if (hits) {
      const content = typeof event.result.content === 'string' ? [{ type: 'text', text: event.result.content }] : [...(event.result.content || [])];
      event.result = { ...event.result, content: [...content, { type: 'text', text: hits }] };
    }
  });
}

export default { id: 'cyber-simple-english', setup };
