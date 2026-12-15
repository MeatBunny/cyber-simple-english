const assert = require('node:assert/strict');
const { spawnSync } = require('node:child_process');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const test = require('node:test');

const {
  FALLBACK_CONTEXT,
  MAX_CHARS,
  buildContext,
  CYBER_PARTS,
  SKILL_FILE,
  SKILL_POINTER,
  SKILL_TOOL,
  cyberEvent,
  cyberPart,
  cyberParts,
  cyberPointer,
  promptCandidates,
  readFirstFile,
  stripFrontmatter,
} = require('./cyber-simple-english-activate');

const SCRIPT = path.join(__dirname, 'cyber-simple-english-activate.js');
const REPO_PROMPT = path.join(__dirname, '..', '..', 'prompts', 'system-prompt.md');

function tmpRoot(promptText) {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'cse-hook-'));
  fs.mkdirSync(path.join(root, 'prompts'));
  if (promptText !== undefined) {
    fs.writeFileSync(path.join(root, 'prompts', 'system-prompt.md'), promptText);
  }
  return root;
}

function runHook(env) {
  return spawnSync(process.execPath, [SCRIPT], { env: { ...process.env, PLUGIN_ROOT: '', CLAUDE_PLUGIN_ROOT: '', ...env }, encoding: 'utf8' });
}

test('prefers the prompt under the plugin root', () => {
  assert.equal(promptCandidates('/plugin', '/plugin/src/hooks')[0], '/plugin/prompts/system-prompt.md');
});

test('falls back to the repository layout without a plugin root', () => {
  assert.equal(promptCandidates(undefined, '/repo/src/hooks')[0], '/repo/prompts/system-prompt.md');
});

test('skips an unreadable candidate and reads the next one', (t) => {
  if (process.getuid && process.getuid() === 0) {
    t.skip('root can read mode 000 files');
    return;
  }
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'cse-read-'));
  const locked = path.join(dir, 'locked.md');
  const open = path.join(dir, 'open.md');
  fs.writeFileSync(locked, 'SECRET');
  fs.chmodSync(locked, 0o000);
  fs.writeFileSync(open, 'OPEN');
  assert.equal(readFirstFile([locked, open]), 'OPEN');
  fs.chmodSync(locked, 0o644);
});

test('skips a directory candidate', () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'cse-dir-'));
  const asDir = path.join(dir, 'system-prompt.md');
  fs.mkdirSync(asDir);
  const file = path.join(dir, 'real.md');
  fs.writeFileSync(file, 'REAL');
  assert.equal(readFirstFile([asDir, file]), 'REAL');
});

test('returns an empty string when every candidate fails', () => {
  assert.equal(readFirstFile(['/nonexistent/a.md', '/nonexistent/b.md']), '');
});

test('removes YAML frontmatter with LF or CRLF line endings', () => {
  assert.equal(stripFrontmatter('---\nname: x\n---\nBody'), 'Body');
  assert.equal(stripFrontmatter('---\r\nname: x\r\n---\r\nBody'), 'Body');
});

test('uses the fallback ruleset when there is no prompt text', () => {
  assert.equal(buildContext(''), FALLBACK_CONTEXT);
});

test('the shipped prompt fits under the Claude Code stdout cap', () => {
  const out = buildContext(fs.readFileSync(REPO_PROMPT, 'utf8'));
  assert.ok(out.length <= MAX_CHARS, `${out.length} > ${MAX_CHARS}`);
  assert.ok(out.includes('THE REPLY'));
  assert.ok(!out.includes('Standalone system prompt'), 'the page title leaked');
  assert.ok(!out.includes('Word-budget'), 'the word-budget section leaked');
  assert.ok(!out.includes('paste this block'), 'the packaging paragraph leaked');
  assert.ok(out.startsWith('CYBER SIMPLE ENGLISH SKILL ACTIVE AUTOMATICALLY'));
});

test('names the absolute path of the cyber term table, inside the cap', () => {
  const pointer = cyberPointer(undefined, __dirname);
  const file = path.resolve(__dirname, '..', '..', 'skills', 'cyber-simple-english', 'references', 'cyber-terms.md');
  assert.ok(pointer.includes(file), pointer);
  const out = buildContext(fs.readFileSync(REPO_PROMPT, 'utf8'), pointer);
  assert.ok(out.endsWith(pointer) && out.length <= MAX_CHARS, `${out.length}`);
  assert.equal(cyberPointer('/nonexistent', '/nonexistent/a/b'), '');
});

test('the Claude Code session hook points to the skill, inside the cap', () => {
  const out = buildContext(fs.readFileSync(REPO_PROMPT, 'utf8'), SKILL_POINTER);
  assert.ok(out.endsWith(SKILL_POINTER) && out.length <= MAX_CHARS, `${out.length}`);
  const hooks = JSON.parse(fs.readFileSync(path.resolve(__dirname, '..', '..', '.claude-plugin', 'plugin.json'), 'utf8')).hooks;
  assert.deepEqual(hooks.SessionStart[0].hooks.map((h) => h.command.split('.js" ')[1]), ['--skill-pointer']);
});

test('Claude Code gets the Skill tool line and Codex gets the file line', () => {
  for (const [args, own, other] of [[['--skill-pointer'], SKILL_TOOL, SKILL_FILE], [[], SKILL_FILE, SKILL_TOOL]]) {
    const r = spawnSync(process.execPath, [SCRIPT, ...args], { env: { ...process.env, PLUGIN_ROOT: '', CLAUDE_PLUGIN_ROOT: '' }, encoding: 'utf8' });
    assert.equal(r.status, 0);
    assert.ok(r.stdout.includes(own) && !r.stdout.includes(other), r.stdout.slice(0, 300));
  }
});

test('the Codex hook runs for each SessionStart source', () => {
  const hooks = JSON.parse(fs.readFileSync(path.resolve(__dirname, '..', '..', '.codex-plugin', 'hooks.json'), 'utf8')).hooks;
  const matcher = new RegExp(hooks.SessionStart[0].matcher);
  for (const source of ['startup', 'resume', 'clear', 'compact', 'fork']) {
    assert.ok(matcher.test(source), source);
  }
});

test('sends the whole cyber term table in parts that fit the cap', () => {
  const file = path.resolve(__dirname, '..', '..', 'skills', 'cyber-simple-english', 'references', 'cyber-terms.md');
  const text = fs.readFileSync(file, 'utf8').trim();
  const parts = cyberParts(text);
  assert.equal(parts.join('\n'), text);
  assert.ok(parts.length <= CYBER_PARTS, `${parts.length} parts, but plugin.json runs ${CYBER_PARTS} commands`);
  const hooks = JSON.parse(fs.readFileSync(path.resolve(__dirname, '..', '..', '.claude-plugin', 'plugin.json'), 'utf8')).hooks;
  const skill = hooks.PostToolUse.find((entry) => entry.matcher === 'Skill');
  for (const entry of [skill, hooks.UserPromptExpansion[0]]) {
    assert.deepEqual(entry.hooks.map((h) => h.command.split('.js" ')[1]), Array.from({ length: CYBER_PARTS }, (_, i) => `--cyber ${i + 1}`));
  }
  assert.ok(new RegExp(hooks.UserPromptExpansion[0].matcher).test('cyber-simple-english:cyber-simple-english'));
  for (let n = 1; n <= parts.length; n += 1) {
    const out = cyberPart(undefined, __dirname, n);
    assert.ok(out.length <= MAX_CHARS, `part ${n} is ${out.length} characters`);
    assert.ok(out.startsWith(`CYBERSECURITY TERM TABLE, part ${n} of ${parts.length}`));
  }
  assert.equal(cyberPart(undefined, __dirname, parts.length + 1), '');
  assert.equal(cyberPart('/nonexistent', '/nonexistent/a/b', 1), '');
});

test('sends a part only when the event loads this skill', () => {
  const sent = (event) => cyberEvent(JSON.stringify(event), 'PART');
  for (const event of [
    { hook_event_name: 'PostToolUse', tool_name: 'Skill', tool_input: { skill: 'cyber-simple-english:cyber-simple-english' } },
    { hook_event_name: 'PostToolUse', tool_name: 'Skill', tool_input: { skill: 'cyber-simple-english' } },
    { hook_event_name: 'UserPromptExpansion', command_name: 'cyber-simple-english:cyber-simple-english' },
  ]) {
    assert.deepEqual(JSON.parse(sent(event)), { hookSpecificOutput: { hookEventName: event.hook_event_name, additionalContext: 'PART' } });
  }
  assert.equal(sent({ hook_event_name: 'PostToolUse', tool_input: { skill: 'not-cyber-simple-english' } }), '');
  assert.equal(sent({ hook_event_name: 'UserPromptExpansion', command_name: 'deploy' }), '');
  assert.equal(cyberEvent(JSON.stringify({ tool_input: { skill: 'cyber-simple-english' } }), ''), '');
  assert.equal(cyberEvent('not json', 'PART'), '');
});

test('main() sends a table part as additionalContext when the skill loads', () => {
  const event = { hook_event_name: 'PostToolUse', tool_name: 'Skill', tool_input: { skill: 'cyber-simple-english:cyber-simple-english' } };
  const r = spawnSync(process.execPath, [SCRIPT, '--cyber', '1'], { env: { ...process.env, PLUGIN_ROOT: '', CLAUDE_PLUGIN_ROOT: '' }, input: JSON.stringify(event), encoding: 'utf8' });
  assert.equal(r.status, 0);
  const out = JSON.parse(r.stdout).hookSpecificOutput;
  assert.equal(out.hookEventName, 'PostToolUse');
  assert.ok(out.additionalContext.startsWith('CYBERSECURITY TERM TABLE, part 1 of'), out.additionalContext.slice(0, 80));
});

test('the OpenCode plugin checks a Markdown file', async () => {
  const plugin = (await import('./opencode-plugin.mjs')).default;
  const hooks = await plugin.server({ directory: os.tmpdir() });
  const file = path.join(fs.mkdtempSync(path.join(os.tmpdir(), 'cse-')), 'runbook.md');
  fs.writeFileSync(file, 'Then remediate the host.\n');
  const result = { output: 'Wrote file successfully.' };
  await hooks['tool.execute.after']({ tool: 'write', args: { filePath: file } }, result);
  assert.ok(result.output.includes('cyber term: remediate'), result.output);
  const other = { output: 'ok' };
  await hooks['tool.execute.after']({ tool: 'bash', args: { command: 'ls' } }, other);
  assert.equal(other.output, 'ok');
});

test('the OpenCode plugin has the v1 and the v2 entry points', async () => {
  const { default: plugin, SKILLS_DIR } = await import('./opencode-plugin.mjs');
  assert.equal(plugin.id, 'cyber-simple-english');
  assert.equal(typeof plugin.server, 'function');
  const sources = [];
  const context = { skill: { transform: async (callback) => callback({ source: (source) => sources.push(source) }) } };
  await plugin.setup(context);
  assert.deepEqual(sources, [{ type: 'directory', path: SKILLS_DIR }]);
  assert.ok(fs.existsSync(path.join(SKILLS_DIR, 'cyber-simple-english', 'SKILL.md')));
});

test('an oversized prompt falls back instead of getting cut mid-sentence', () => {
  const out = buildContext('x'.repeat(MAX_CHARS + 1));
  assert.equal(out, FALLBACK_CONTEXT);
});

test('main() reads the prompt from CLAUDE_PLUGIN_ROOT', () => {
  const root = tmpRoot('CLAUDE-COPY');
  const r = runHook({ CLAUDE_PLUGIN_ROOT: root });
  assert.equal(r.status, 0);
  assert.ok(r.stdout.includes('CLAUDE-COPY'));
});

test('main() reads the prompt from PLUGIN_ROOT (Codex)', () => {
  const root = tmpRoot('CODEX-COPY');
  const r = runHook({ PLUGIN_ROOT: root });
  assert.equal(r.status, 0);
  assert.ok(r.stdout.includes('CODEX-COPY'));
});

test('main() exits 0 with the fallback when no candidate exists', () => {
  // Copy the script somewhere with no prompts/ nearby, so the repository
  // layout cannot rescue it, then point the plugin root at an empty tree.
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'cse-main-'));
  const script = path.join(dir, 'a', 'b', 'hook.js');
  fs.mkdirSync(path.dirname(script), { recursive: true });
  fs.copyFileSync(SCRIPT, script);
  const root = tmpRoot(undefined);
  const r = spawnSync(process.execPath, [script], { env: { ...process.env, PLUGIN_ROOT: '', CLAUDE_PLUGIN_ROOT: root }, encoding: 'utf8' });
  assert.equal(r.status, 0);
  assert.equal(r.stdout, FALLBACK_CONTEXT);
});
