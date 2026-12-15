// OpenCode plugin for Cyber Simple English.
//
// Add the absolute path of this file to the "plugin" array of opencode.json.
// The default export is one object that the two plugin formats of OpenCode
// both read:
//
// - "server" is for the current runtime. After a write or an edit of a
//   Markdown file, it runs the same file check as the Claude Code hook
//   (lint_hook.py) and adds the hits to the tool output. The check is advisory.
// - "setup" is for the v2 runtime (@opencode-ai/plugin/v2/promise). It
//   registers the skill in this clone. The v2 plugin API has no hook on a tool
//   call, so the file check does not run there.
//
// The rules do not come from this plugin: load them with the "instructions"
// field (see "OpenCode" in docs/agent-integrations.md). The term table is in the skill, which
// the agent loads on demand. OpenCode has no check of the chat reply.

import { spawnSync } from 'node:child_process';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url));
const FILE_TOOLS = new Set(['write', 'edit']);

// The directory that holds the skill directory of this clone.
export const SKILLS_DIR = path.resolve(here, '..', '..', 'skills');

// The file check reads a Claude Code PostToolUse event, so the plugin sends one.
export function fileCheck(filePath, cwd) {
  if (typeof filePath !== 'string' || !filePath.endsWith('.md')) {
    return '';
  }
  const event = { hook_event_name: 'PostToolUse', tool_input: { file_path: filePath }, cwd };
  const run = spawnSync('python3', [path.join(here, 'lint_hook.py')], { input: JSON.stringify(event), encoding: 'utf8', timeout: 10000 });
  return run.status === 2 ? run.stderr.trim() : '';
}

async function server({ directory }) {
  return {
    'tool.execute.after': async (input, output) => {
      if (!FILE_TOOLS.has(input.tool)) {
        return;
      }
      const hits = fileCheck(input.args && (input.args.filePath || input.args.file_path), directory);
      if (hits) {
        output.output = `${output.output}\n\n${hits}`;
      }
    },
  };
}

async function setup(context) {
  await context.skill.transform((draft) => {
    draft.source({ type: 'directory', path: SKILLS_DIR });
  });
}

export default { id: 'cyber-simple-english', server, setup };
