const assert = require('node:assert/strict');
const { spawnSync } = require('node:child_process');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const test = require('node:test');

const {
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
} = require('./cyber-simple-english-activate');

const SCRIPT = path.join(__dirname, 'cyber-simple-english-activate.js');
const SKILL_DIR = path.resolve(__dirname, '..', '..', 'skills', 'cyber-simple-english');
// The session text goes into each session of each project. Codex cuts hook output at about 2,500 tokens.
const MAX_START_CHARS = 700;

function runHook(args, { input, ...env } = {}) {
  return spawnSync(process.execPath, [SCRIPT, ...args], { env: { ...process.env, PLUGIN_ROOT: '', CLAUDE_PLUGIN_ROOT: '', ...env }, input, encoding: 'utf8' });
}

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

test('the session text is short and holds no rule block', () => {
  for (const text of [sessionText(true), sessionText(false, undefined, __dirname)]) {
    assert.ok(text.length > 0 && text.length <= MAX_START_CHARS, `${text.length} > ${MAX_START_CHARS}`);
    assert.ok(text.startsWith('The cyber-simple-english skill is installed.'), text);
    assert.ok(text.includes('The rules do not apply to other work unless the user asks for this style.'), text);
    assert.ok(!text.includes('Modals:') && !/[A-Z]{4,} [A-Z]{4,}/.test(text) && !text.includes('\n'), text);
  }
});

test('Claude Code gets the Skill tool and Codex gets the absolute path of the skill', () => {
  const claude = runHook(['--skill-pointer']);
  const codex = runHook([]);
  assert.equal(claude.status, 0);
  assert.equal(codex.status, 0);
  assert.ok(claude.stdout.includes('it loads the skill with the Skill tool') && !claude.stdout.includes(SKILL_DIR), claude.stdout);
  assert.ok(codex.stdout.includes(`it reads two files in ${SKILL_DIR}: SKILL.md, then references/cyber-terms.md.`), codex.stdout);
  assert.ok(!codex.stdout.includes('Skill tool'), codex.stdout);
  const hooks = JSON.parse(fs.readFileSync(path.resolve(__dirname, '..', '..', '.claude-plugin', 'plugin.json'), 'utf8')).hooks;
  assert.deepEqual(hooks.SessionStart[0].hooks.map((h) => h.command.split('.js" ')[1]), ['--skill-pointer']);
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

test('a skill load marks the session and removes the old marks', () => {
  const data = fs.mkdtempSync(path.join(os.tmpdir(), 'cse-data-'));
  const sessions = path.join(data, 'sessions');
  recordSession(data, { session_id: 'old' });
  const past = new Date(Date.now() - 31 * 24 * 60 * 60 * 1000);
  fs.utimesSync(path.join(sessions, 'old'), past, past);
  recordSession(data, { session_id: 'abc-123' });
  assert.deepEqual(fs.readdirSync(sessions), ['abc-123']);
  for (const event of [null, {}, { session_id: '../escape' }, { session_id: 7 }]) {
    recordSession(data, event);
  }
  recordSession('', { session_id: 'no-data-directory' });
  recordSession(path.join(sessions, 'abc-123'), { session_id: 'data-directory-is-a-file' });
  assert.deepEqual(fs.readdirSync(data), ['sessions']);
  assert.deepEqual(fs.readdirSync(sessions), ['abc-123']);
});

test('an old entry that the cleanup cannot remove does not stop the cleanup', (t) => {
  const data = fs.mkdtempSync(path.join(os.tmpdir(), 'cse-data-'));
  const sessions = path.join(data, 'sessions');
  const past = new Date(Date.now() - 31 * 24 * 60 * 60 * 1000);
  fs.mkdirSync(path.join(sessions, 'a-directory'), { recursive: true });
  fs.writeFileSync(path.join(sessions, 'old'), '');
  for (const name of ['a-directory', 'old']) {
    fs.utimesSync(path.join(sessions, name), past, past);
  }
  // readdirSync has no fixed order. Here the entry with no file and the directory come first.
  t.mock.method(fs, 'readdirSync', () => ['no-file', 'a-directory', 'old', 'abc-123']);
  recordSession(data, { session_id: 'abc-123' });
  t.mock.restoreAll();
  assert.deepEqual(fs.readdirSync(sessions).sort(), ['a-directory', 'abc-123']);
});

test('the file check and the reply check show no status message', () => {
  // Their hook starts in each session, also where the checks are off.
  const hooks = JSON.parse(fs.readFileSync(path.resolve(__dirname, '..', '..', '.claude-plugin', 'plugin.json'), 'utf8')).hooks;
  const checks = [hooks.PostToolUse.find((entry) => entry.matcher === 'Write|Edit|MultiEdit'), hooks.Stop[0]];
  assert.deepEqual(checks.flatMap((entry) => entry.hooks.filter((h) => 'statusMessage' in h)), []);
});

test('main() marks the session only when the event loads this skill', () => {
  const data = fs.mkdtempSync(path.join(os.tmpdir(), 'cse-data-'));
  const load = (part, event) => runHook(['--cyber', part], { CLAUDE_PLUGIN_DATA: data, input: JSON.stringify(event) });
  const skill = { hook_event_name: 'PostToolUse', tool_name: 'Skill', tool_input: { skill: 'cyber-simple-english:cyber-simple-english' } };
  load('1', { ...skill, session_id: 'other-skill', tool_input: { skill: 'deploy' } });
  load('2', { ...skill, session_id: 'part-2' });
  assert.deepEqual(fs.readdirSync(data), []);
  assert.equal(load('1', { ...skill, session_id: 'tool' }).status, 0);
  load('1', { hook_event_name: 'UserPromptExpansion', command_name: 'cyber-simple-english:cyber-simple-english', session_id: 'command' });
  assert.deepEqual(fs.readdirSync(path.join(data, 'sessions')).sort(), ['command', 'tool']);
});

test('a Codex shell command whose output shows SKILL.md of this skill marks the session', (t) => {
  const data = fs.mkdtempSync(path.join(os.tmpdir(), 'cse-data-'));
  t.after(() => fs.rmSync(data, { recursive: true }));
  // Codex 0.180.0 gives the output of the command in tool_response, and the directory of the command in cwd.
  const bash = (command, session, cwd = data) => {
    const output = spawnSync('/bin/bash', ['-c', command], { cwd, encoding: 'utf8' });
    return { hook_event_name: 'PostToolUse', tool_name: 'Bash', session_id: session, cwd, tool_input: { command }, tool_response: output.stdout + output.stderr };
  };
  const read = (event) => runHook(['--skill-read'], { CLAUDE_PLUGIN_DATA: data, input: JSON.stringify(event) });
  // Two skills with similar names, and a read that fails.
  for (const name of ['not-cyber-simple-english', 'cyber-simple-english-extra']) {
    fs.mkdirSync(path.join(data, name));
    fs.writeFileSync(path.join(data, name, 'SKILL.md'), `---\nname: ${name}\n---\n`);
  }
  const none = ['ls', 'cat not-cyber-simple-english/SKILL.md', 'cat cyber-simple-english-extra/SKILL.md', `ls ${SKILL_DIR}`,
    `cat ${SKILL_DIR}/references/cyber-terms.md`, `grep -rn '^name:' ${SKILL_DIR}`, 'cat /nonexistent/cyber-simple-english/SKILL.md'];
  for (const command of none) {
    assert.equal(skillRead(JSON.stringify(bash(command, 'none'))), null, command);
    read(bash(command, 'none'));
  }
  for (const input of ['', 'not json', '{}', '{"tool_response": 7}', '{"tool_response": {"output": "name: cyber-simple-english"}}',
    JSON.stringify({ session_id: 'none', tool_input: { command: `cat ${SKILL_DIR}/SKILL.md` } })]) {
    assert.equal(skillRead(input), null, input);
    assert.deepEqual([read(input).status, read(input).stdout], [0, '']);
  }
  assert.deepEqual(fs.readdirSync(data).sort(), ['cyber-simple-english-extra', 'not-cyber-simple-english']);
  const out = read(bash(`cat ${SKILL_DIR}/SKILL.md`, 'absolute'));
  assert.deepEqual([out.status, out.stdout, out.stderr], [0, '', '']);
  // The forms of a read that the session text suggests.
  read(bash('cat SKILL.md references/cyber-terms.md', 'directory', SKILL_DIR));
  read(bash(`cd ${SKILL_DIR} && cat SKILL.md references/cyber-terms.md`, 'cd'));
  read(bash(`d=${SKILL_DIR}; cat "$d/SKILL.md"`, 'variable'));
  read(bash(`cat ${SKILL_DIR}/*.md`, 'glob'));
  read(bash(`cat ${SKILL_DIR}/{SKILL.md,references/cyber-terms.md}`, 'braces'));
  read(bash("sed -n '1,200p' 'skills/cyber-simple-english/SKILL.md'", 'relative', path.resolve(SKILL_DIR, '..', '..')));
  read(bash(`nl -ba ${SKILL_DIR}/SKILL.md`, 'numbered'));
  // Codex puts a note before a long output.
  const long = bash(`cat ${SKILL_DIR}/SKILL.md`, 'truncated');
  read({ ...long, tool_response: `Warning: truncated output (original token count: 3798)\nTotal output lines: 99\n\n${long.tool_response}` });
  read(bash(`cat ${SKILL_DIR}/SKILL.md`, '../escape'));
  assert.deepEqual(fs.readdirSync(path.join(data, 'sessions')).sort(), ['absolute', 'braces', 'cd', 'directory', 'glob', 'numbered', 'relative', 'truncated', 'variable']);
});

test('a Codex prompt that names this skill marks the session', (t) => {
  const data = fs.mkdtempSync(path.join(os.tmpdir(), 'cse-data-'));
  t.after(() => fs.rmSync(data, { recursive: true }));
  const prompt = (text, session = 'none') => JSON.stringify({ hook_event_name: 'UserPromptSubmit', session_id: session, turn_id: 't1', cwd: data, prompt: text });
  const named = (input) => runHook(['--skill-named'], { CLAUDE_PLUGIN_DATA: data, input });
  const none = ['', 'not json', '{}', '{"prompt": 7}', prompt('Write a note.'), prompt('Use cyber-simple-english for this note.'),
    prompt('$not-cyber-simple-english'), prompt('$cyber-simple-english-extra'), prompt('$other:cyber-simple-english'),
    prompt('$cyber-simple-english:other'), prompt('echo $$cyber-simple-english'), prompt('PRICE$cyber-simple-english')];
  for (const input of none) {
    assert.equal(skillNamed(input), null, input);
    assert.deepEqual([named(input).status, named(input).stdout, named(input).stderr], [0, '', ''], input);
  }
  assert.deepEqual(fs.readdirSync(data), []);
  // Codex 0.180.0 names the skill of a plugin with the plugin name before it. A skill from a skill directory has only its own name.
  named(prompt('Use $cyber-simple-english:cyber-simple-english. Write a note.', 'plugin'));
  named(prompt('$cyber-simple-english Write a note.', 'start'));
  named(prompt('Rewrite this step with $cyber-simple-english: "Read the log."', 'colon'));
  named(prompt('Rewrite this step.\n($cyber-simple-english)', 'end'));
  const out = named(prompt('$cyber-simple-english', '../escape'));
  // Codex adds the plain output of this hook to the context of the model.
  assert.deepEqual([out.status, out.stdout, out.stderr], [0, '', '']);
  assert.deepEqual(fs.readdirSync(path.join(data, 'sessions')).sort(), ['colon', 'end', 'plugin', 'start']);
  const hooks = JSON.parse(fs.readFileSync(path.resolve(__dirname, '..', '..', '.codex-plugin', 'hooks.json'), 'utf8')).hooks;
  assert.deepEqual(hooks.UserPromptSubmit, [{ hooks: [{ type: 'command', command: 'command -v node >/dev/null || exit 0; if [ -n "${PLUGIN_ROOT}" ]; then node "${PLUGIN_ROOT}/src/hooks/cyber-simple-english-activate.js" --skill-named; fi', timeout: 5 }] }]);
});

test('the Codex plugin marks the session after a shell command and checks a file after a patch', () => {
  const hooks = JSON.parse(fs.readFileSync(path.resolve(__dirname, '..', '..', '.codex-plugin', 'hooks.json'), 'utf8')).hooks;
  // Codex names a shell command Bash and a file edit apply_patch in the hook input.
  const commands = (tool) => hooks.PostToolUse.filter((entry) => new RegExp(entry.matcher).test(tool)).flatMap((entry) => entry.hooks.map((h) => h.command));
  assert.deepEqual(commands('Bash'), ['command -v node >/dev/null || exit 0; if [ -n "${PLUGIN_ROOT}" ]; then node "${PLUGIN_ROOT}/src/hooks/cyber-simple-english-activate.js" --skill-read; fi']);
  assert.deepEqual(commands('apply_patch'), ['command -v python3 >/dev/null || exit 0; if [ -n "${PLUGIN_ROOT}" ]; then python3 -B "${PLUGIN_ROOT}/src/hooks/lint_hook.py"; fi']);
  assert.deepEqual(commands('mcp__fs__read'), []);
  // These hooks start in each session, also where the checks are off.
  assert.deepEqual(hooks.PostToolUse.flatMap((entry) => entry.hooks.filter((h) => 'statusMessage' in h)), []);
});

test('the Codex plugin checks the reply at the end of a turn', () => {
  const hooks = JSON.parse(fs.readFileSync(path.resolve(__dirname, '..', '..', '.codex-plugin', 'hooks.json'), 'utf8')).hooks;
  assert.deepEqual(hooks.Stop, [{ hooks: [{ type: 'command', command: 'command -v python3 >/dev/null || exit 0; if [ -n "${PLUGIN_ROOT}" ]; then python3 -B "${PLUGIN_ROOT}/src/hooks/lint_hook.py"; fi', timeout: 10 }] }]);
});

test('the hook commands of the Codex plugin stay quiet on a system with no node or python3, and write no file in the plugin', (t) => {
  const hooks = JSON.parse(fs.readFileSync(path.resolve(__dirname, '..', '..', '.codex-plugin', 'hooks.json'), 'utf8')).hooks;
  const commands = Object.values(hooks).flat().flatMap((entry) => entry.hooks.map((h) => h.command));
  assert.equal(commands.length, 5);
  const home = fs.mkdtempSync(path.join(os.tmpdir(), 'cse-home-'));
  t.after(() => fs.rmSync(home, { recursive: true }));
  // Codex shows a hook that exits with another status as a failed hook, after each shell command or patch.
  const event = JSON.stringify({ hook_event_name: 'PostToolUse', tool_name: 'Bash', session_id: 's1', tool_input: { command: 'ls' }, tool_response: '' });
  for (const command of commands) {
    const env = { PATH: path.join(home, 'no-such-directory'), HOME: home, PLUGIN_ROOT: path.resolve(__dirname, '..', '..'), CLAUDE_PLUGIN_DATA: home };
    const out = spawnSync('/bin/sh', ['-c', command], { input: event, encoding: 'utf8', env });
    assert.deepEqual([out.status, out.stdout, out.stderr], [0, '', ''], command);
    // Without -B, Python writes a __pycache__ directory in the copy of the plugin.
    assert.equal(command.includes('python3 '), command.includes('python3 -B '), command);
  }
});

// The Gemini CLI extension as the release workflow builds it.
function geminiExtension() {
  const directory = path.join(fs.mkdtempSync(path.join(os.tmpdir(), 'cse-gemini-')), 'extension');
  const build = spawnSync('sh', [path.resolve(__dirname, '..', '..', 'tools', 'gemini-extension.sh'), directory], { encoding: 'utf8' });
  assert.equal(build.status, 0, build.stderr);
  return directory;
}

test('the Gemini CLI extension holds the skill and a short context file with no rule block', () => {
  const directory = geminiExtension();
  const manifest = JSON.parse(fs.readFileSync(path.join(directory, 'gemini-extension.json'), 'utf8'));
  assert.deepEqual([manifest.name, manifest.contextFileName], ['cyber-simple-english', 'GEMINI.md']);
  const text = fs.readFileSync(path.join(directory, manifest.contextFileName), 'utf8');
  assert.ok(text.length <= MAX_START_CHARS && text.startsWith('The cyber-simple-english skill is installed.'), text);
  assert.ok(text.endsWith(' it loads the skill with the activate_skill tool.\n'), text);
  assert.ok(!text.includes('Modals:') && !/[A-Z]{4,} [A-Z]{4,}/.test(text), text);
  // Gemini CLI lists each skill in the skills directory of an extension.
  const skill = path.join('skills', 'cyber-simple-english');
  assert.equal(fs.readFileSync(path.join(directory, skill, 'SKILL.md'), 'utf8'), fs.readFileSync(path.join(SKILL_DIR, 'SKILL.md'), 'utf8'));
  assert.ok(fs.existsSync(path.join(directory, skill, 'references', 'cyber-terms.md')));
});

test('a Gemini CLI activate_skill call for this skill marks the session', () => {
  const activate = (name, extra) => JSON.stringify({ hook_event_name: 'AfterTool', tool_name: 'activate_skill', session_id: 's1', tool_input: { name }, tool_response: { llmContent: '<activated_skill>' }, ...extra });
  assert.equal(skillActivated(activate('cyber-simple-english')).session_id, 's1');
  assert.equal(skillActivated(activate('cyber-simple-english', { tool_response: undefined })).session_id, 's1');
  const inputs = ['', 'not json', '{}', '{"tool_name": "activate_skill"}', '{"tool_name": "activate_skill", "tool_input": "text"}',
    activate('skill-creator'), activate('not-cyber-simple-english'), activate(7), activate('cyber-simple-english', { tool_name: 'read_file' }),
    activate('cyber-simple-english', { tool_response: { error: { message: 'Skill not found.' } } })];
  for (const input of inputs) {
    assert.equal(skillActivated(input), null, input);
  }
});

// Gemini CLI skips an extension when a file in its directory is new or changed.
const filesOf = (directory) => fs.readdirSync(directory, { recursive: true }).sort();

// Gemini CLI puts the path of the extension in ${extensionPath} and runs the command in a shell.
function geminiHooks(directory, tool) {
  const hooks = JSON.parse(fs.readFileSync(path.join(directory, 'hooks', 'hooks.json'), 'utf8')).hooks;
  return hooks.AfterTool.filter((entry) => new RegExp(entry.matcher).test(tool)).flatMap((entry) => entry.hooks);
}

test('the Gemini CLI extension marks the session after activate_skill and checks a file after a write', () => {
  const directory = geminiExtension();
  const files = filesOf(directory);
  const home = fs.mkdtempSync(path.join(os.tmpdir(), 'cse-home-'));
  const names = (tool) => geminiHooks(directory, tool).map((h) => h.name);
  assert.deepEqual(names('activate_skill'), ['cyber-simple-english-skill-load']);
  assert.deepEqual([names('write_file'), names('replace')], [['cyber-simple-english-file-check'], ['cyber-simple-english-file-check']]);
  assert.deepEqual([names('read_file'), names('run_shell_command'), names('mcp_fs_write_file')], [[], [], []]);
  const run = (tool, event, env) => {
    const [hook] = geminiHooks(directory, tool);
    const command = hook.command.replaceAll('${extensionPath}', directory);
    const out = spawnSync('/bin/sh', ['-c', command], { input: JSON.stringify({ hook_event_name: 'AfterTool', tool_name: tool, session_id: 's1', ...event }), encoding: 'utf8', env: { PATH: process.env.PATH, HOME: home, ...env } });
    return [out.status, out.stdout, out.stderr];
  };
  const file = path.join(home, 'notes.md');
  fs.writeFileSync(file, 'You should simply restart the service.\n');
  const write = { tool_input: { file_path: file, content: 'You should simply restart the service.\n' } };
  assert.deepEqual(run('write_file', write), [0, '', '']);
  assert.deepEqual(run('activate_skill', { tool_input: { name: 'skill-creator' } }), [0, '', '']);
  assert.ok(!fs.existsSync(path.join(home, '.local')));
  assert.deepEqual(run('activate_skill', { tool_input: { name: 'cyber-simple-english' } }), [0, '', '']);
  assert.deepEqual(fs.readdirSync(path.join(home, '.local', 'state', 'cyber-simple-english', 'sessions')), ['s1']);
  const [status, stdout, stderr] = run('write_file', write);
  assert.deepEqual([status, stderr], [0, '']);
  assert.match(JSON.parse(stdout).hookSpecificOutput.additionalContext, /^cyber-simple-english: notes\.md has /);
  assert.deepEqual(run('write_file', write, { CYBER_SIMPLE_ENGLISH_CHECKS: 'off' }), [0, '', '']);
  assert.deepEqual(filesOf(directory), files);
  // Gemini CLI reads the stderr of a failed command as a decision. A system with no node or python3 stays quiet.
  for (const tool of ['activate_skill', 'write_file']) {
    assert.deepEqual(run(tool, write, { PATH: path.join(home, 'no-such-directory') }), [0, '', ''], tool);
  }
});

test('the Gemini CLI extension checks the reply at the end of a turn', () => {
  const directory = geminiExtension();
  const files = filesOf(directory);
  const home = fs.mkdtempSync(path.join(os.tmpdir(), 'cse-home-'));
  const hooks = JSON.parse(fs.readFileSync(path.join(directory, 'hooks', 'hooks.json'), 'utf8')).hooks;
  assert.deepEqual(hooks.AfterAgent.map((entry) => [entry.matcher, entry.hooks.map((h) => h.name)]), [[undefined, ['cyber-simple-english-reply-check']]]);
  const command = hooks.AfterAgent[0].hooks[0].command.replaceAll('${extensionPath}', directory);
  const event = { hook_event_name: 'AfterAgent', session_id: 's1', prompt: 'Write a note.', prompt_response: 'Great question! I wrote out.md.', stop_hook_active: false };
  const run = (env) => {
    const out = spawnSync('/bin/sh', ['-c', command], { input: JSON.stringify(event), encoding: 'utf8', env: { PATH: process.env.PATH, HOME: home, ...env } });
    return [out.status, out.stdout, out.stderr];
  };
  assert.deepEqual(run(), [0, '', '']);
  fs.mkdirSync(path.join(home, '.local', 'state', 'cyber-simple-english', 'sessions'), { recursive: true });
  fs.writeFileSync(path.join(home, '.local', 'state', 'cyber-simple-english', 'sessions', 's1'), '');
  const [status, stdout, stderr] = run();
  assert.deepEqual([status, stderr, Object.keys(JSON.parse(stdout))], [0, '', ['systemMessage']]);
  assert.deepEqual(filesOf(directory), files);
  assert.deepEqual(run({ PATH: path.join(home, 'no-such-directory') }), [0, '', '']);
});

test('Copilot CLI gets the session text as additionalContext, with the skill tool', () => {
  const out = runHook(['--copilot']);
  assert.deepEqual([out.status, out.stderr], [0, '']);
  const output = JSON.parse(out.stdout);
  assert.deepEqual(Object.keys(output), ['additionalContext']);
  const text = output.additionalContext;
  assert.ok(text.length <= MAX_START_CHARS && text.startsWith(sessionText(true).split(' Before the agent')[0]), text);
  assert.ok(text.endsWith(' Before the agent writes, rewrites, or checks security text, it loads the skill with the skill tool.'), text);
  assert.ok(!text.includes('Modals:') && !/[A-Z]{4,} [A-Z]{4,}/.test(text) && !text.includes('\n'), text);
});

test('a Copilot CLI skill call for this skill marks the session', () => {
  const skill = (name, extra) => JSON.stringify({ sessionId: 's1', timestamp: 1704614400000, cwd: '/', toolName: 'skill', toolArgs: { skill: name }, toolResult: { resultType: 'success', textResultForLlm: 'ok' }, ...extra });
  assert.deepEqual(copilotSkill(skill('cyber-simple-english')), { session_id: 's1' });
  const inputs = ['', 'not json', '{}', '{"toolName": "skill"}', '{"toolName": "skill", "toolArgs": "text"}',
    skill('skill-creator'), skill('not-cyber-simple-english'), skill(7), skill('cyber-simple-english', { toolName: 'view' })];
  for (const input of inputs) {
    assert.equal(copilotSkill(input), null, input);
  }
  const data = fs.mkdtempSync(path.join(os.tmpdir(), 'cse-data-'));
  const load = (input) => runHook(['--copilot-skill'], { CLAUDE_PLUGIN_DATA: data, input });
  for (const input of [...inputs, skill('cyber-simple-english', { sessionId: '../escape' }), skill('cyber-simple-english', { sessionId: undefined })]) {
    const out = load(input);
    assert.deepEqual([out.status, out.stdout, out.stderr], [0, '', ''], input);
  }
  assert.deepEqual(fs.readdirSync(data), []);
  load(skill('cyber-simple-english'));
  assert.deepEqual(fs.readdirSync(path.join(data, 'sessions')), ['s1']);
});

test('the Copilot CLI plugin gives the session text, marks the session after the skill tool and checks a file after a write', () => {
  const root = path.resolve(__dirname, '..', '..');
  const { hooks } = JSON.parse(fs.readFileSync(path.join(root, '.github', 'plugin', 'plugin.json'), 'utf8'));
  assert.deepEqual(Object.keys(hooks), ['sessionStart', 'postToolUse']);
  // Copilot CLI tests the matcher against the whole name of the tool.
  const after = (tool) => hooks.postToolUse.filter((hook) => new RegExp(`^(?:${hook.matcher})$`).test(tool));
  assert.deepEqual(['skill', 'create', 'edit', 'apply_patch', 'view', 'bash', 'skill_edit'].map((tool) => after(tool).length), [1, 1, 1, 1, 0, 0, 0]);
  assert.deepEqual([after('create'), after('edit')], [after('apply_patch'), after('apply_patch')]);
  const data = fs.mkdtempSync(path.join(os.tmpdir(), 'cse-data-'));
  // Copilot CLI runs the command in bash, with the path of the plugin and of its data directory in the environment.
  const run = (hook, event, env) => {
    const out = spawnSync('/bin/bash', ['-c', hook.bash], { input: JSON.stringify({ sessionId: 's1', cwd: data, ...event }), encoding: 'utf8', env: { PATH: process.env.PATH, COPILOT_PLUGIN_ROOT: root, CLAUDE_PLUGIN_DATA: data, ...env } });
    return [out.status, out.stdout, out.stderr];
  };
  const [status, stdout, stderr] = run(hooks.sessionStart[0], { source: 'new' });
  assert.deepEqual([status, stderr, Object.keys(JSON.parse(stdout))], [0, '', ['additionalContext']]);
  fs.writeFileSync(path.join(data, 'notes.md'), 'You should simply restart the service.\n');
  const create = { toolName: 'create', toolArgs: { path: path.join(data, 'notes.md'), file_text: 'You should simply restart the service.\n' } };
  assert.deepEqual(run(after('create')[0], create), [0, '', '']);
  assert.deepEqual(run(after('skill')[0], { toolName: 'skill', toolArgs: { skill: 'cyber-simple-english' } }), [0, '', '']);
  assert.deepEqual(fs.readdirSync(path.join(data, 'sessions')), ['s1']);
  const report = run(after('create')[0], create);
  assert.deepEqual([report[0], report[2]], [0, '']);
  assert.match(JSON.parse(report[1]).additionalContext, /^cyber-simple-english: notes\.md has /);
  assert.deepEqual(run(after('create')[0], create, { CYBER_SIMPLE_ENGLISH_CHECKS: 'off' }), [0, '', '']);
  // Copilot CLI shows the stderr of a hook that exits with status 2 to the user. A system with no node or python3 stays quiet,
  // and so does a hook that gets no path of the plugin.
  for (const hook of [hooks.sessionStart[0], ...hooks.postToolUse]) {
    assert.deepEqual(run(hook, create, { PATH: path.join(data, 'no-such-directory') }), [0, '', ''], hook.bash);
    assert.deepEqual(run(hook, create, { COPILOT_PLUGIN_ROOT: '' }), [0, '', ''], hook.bash);
  }
});

test('an Antigravity read of SKILL.md of this skill marks the session', () => {
  const skill = '/home/u/.gemini/config/plugins/cyber-simple-english/skills/cyber-simple-english/SKILL.md';
  const read = (file, extra) => JSON.stringify({ hookEventName: 'PostToolUse', conversationId: 's1', rootConversationId: 's1', cwd: '/', toolCall: { id: 'c1', name: 'read_file', args: { Path: file } }, result: 'Showing lines 1-99 of 99', error: '', ...extra });
  assert.deepEqual(antigravitySkill(read(skill)), { session_id: 's1' });
  assert.deepEqual(antigravitySkill(read('C:\\Users\\u\\skills\\cyber-simple-english\\SKILL.md')), { session_id: 's1' });
  // A subagent marks the session of its top-level conversation. Antigravity CLI before 1.5.22 gives only conversationId.
  assert.deepEqual(antigravitySkill(read(skill, { conversationId: 'sub1' })), { session_id: 's1' });
  assert.deepEqual(antigravitySkill(read(skill, { rootConversationId: undefined })), { session_id: 's1' });
  const inputs = ['', 'not json', '{}', '{"toolCall": 7}', '{"toolCall": {"name": "read_file"}}', '{"toolCall": {"name": "read_file", "args": "text"}}',
    read('/home/u/.gemini/config/skills/skill-creator/SKILL.md'), read('/home/u/skills/not-cyber-simple-english/SKILL.md'),
    read('/home/u/skills/cyber-simple-english/references/cyber-terms.md'), read('/home/u/skills/cyber-simple-english/SKILL.md.bak'), read(7),
    read(skill, { result: '', error: 'file does not exist' }), read(skill, { toolCall: { name: 'write_file', args: { Path: skill } } })];
  for (const input of inputs) {
    assert.equal(antigravitySkill(input), null, input);
  }
  const data = fs.mkdtempSync(path.join(os.tmpdir(), 'cse-data-'));
  const load = (input) => runHook(['--antigravity-skill'], { CLAUDE_PLUGIN_DATA: data, input });
  for (const input of [...inputs, read(skill, { rootConversationId: '../escape' }), read(skill, { conversationId: undefined, rootConversationId: undefined })]) {
    const out = load(input);
    assert.deepEqual([out.status, out.stdout, out.stderr], [0, '', ''], input);
  }
  assert.deepEqual(fs.readdirSync(data), []);
  load(read(skill));
  assert.deepEqual(fs.readdirSync(path.join(data, 'sessions')), ['s1']);
});

test('the Antigravity plugin marks the session after a read of the skill and checks a file after a write', () => {
  const root = path.resolve(__dirname, '..', '..');
  const groups = JSON.parse(fs.readFileSync(path.join(root, 'hooks.json'), 'utf8'));
  assert.deepEqual(Object.keys(groups), ['cyber-simple-english']);
  const hooks = groups['cyber-simple-english'];
  assert.deepEqual(Object.keys(hooks), ['PostToolUse']);
  const after = (tool) => hooks.PostToolUse.filter((entry) => new RegExp(entry.matcher).test(tool)).flatMap((entry) => entry.hooks);
  assert.deepEqual(['read_file', 'write_file', 'edit_file', 'run_command', 'read_resource', 'mcp_fs_write_file'].map((tool) => after(tool).length), [1, 1, 1, 0, 0, 0]);
  assert.deepEqual(after('write_file'), after('edit_file'));
  const home = fs.mkdtempSync(path.join(os.tmpdir(), 'cse-home-'));
  const data = path.join(home, 'plugin_data');
  // Antigravity runs the command with sh in the directory of the plugin, with the data directory of the plugin in PLUGIN_DATA.
  const run = (tool, event, env) => {
    const input = JSON.stringify({ hookEventName: 'PostToolUse', conversationId: 's1', rootConversationId: 's1', cwd: home, result: 'Created file.', error: '', ...event });
    const out = spawnSync('/bin/sh', ['-c', after(tool)[0].command], { input, cwd: root, encoding: 'utf8', env: { PATH: process.env.PATH, HOME: home, PLUGIN_DATA: data, ...env } });
    return [out.status, out.stdout, out.stderr];
  };
  const file = path.join(home, 'notes.md');
  fs.writeFileSync(file, 'You should simply restart the service.\n');
  const write = { toolCall: { name: 'write_file', args: { Path: file, Content: 'You should simply restart the service.\n' } } };
  const read = { toolCall: { name: 'read_file', args: { Path: path.join(root, 'skills', 'cyber-simple-english', 'SKILL.md') } } };
  assert.deepEqual(run('write_file', write), [0, '', '']);
  assert.deepEqual(run('read_file', { toolCall: { name: 'read_file', args: { Path: file } } }), [0, '', '']);
  assert.deepEqual(fs.readdirSync(home), ['notes.md']);
  assert.deepEqual(run('read_file', read), [0, '', '']);
  assert.deepEqual(fs.readdirSync(path.join(data, 'sessions')), ['s1']);
  const [status, stdout, stderr] = run('write_file', write);
  assert.deepEqual([status, stderr, Object.keys(JSON.parse(stdout))], [0, '', ['overwriteResult']]);
  assert.match(JSON.parse(stdout).overwriteResult, /^Created file\.\n\ncyber-simple-english: notes\.md has /);
  assert.deepEqual(run('write_file', write, { CYBER_SIMPLE_ENGLISH_CHECKS: 'off' }), [0, '', '']);
  // Without PLUGIN_DATA, the mark goes to the home directory of the user, and the check finds it there.
  assert.deepEqual(run('write_file', write, { PLUGIN_DATA: '' }), [0, '', '']);
  assert.deepEqual(run('read_file', read, { PLUGIN_DATA: '' }), [0, '', '']);
  assert.deepEqual(fs.readdirSync(path.join(home, '.local', 'state', 'cyber-simple-english', 'sessions')), ['s1']);
  assert.match(JSON.parse(run('write_file', write, { PLUGIN_DATA: '' })[1]).overwriteResult, /^Created file\.\n\ncyber-simple-english: notes\.md has /);
  // Antigravity keeps the directory of the plugin read-only, so Python writes no __pycache__ directory there.
  assert.ok(after('write_file')[0].command.includes('python3 -B '));
  // A system with no node or python3 stays quiet.
  for (const tool of ['read_file', 'write_file']) {
    assert.deepEqual(run(tool, write, { PATH: path.join(home, 'no-such-directory') }), [0, '', ''], tool);
  }
});

test('the OpenCode plugin gives a write, an edit and a patch the form of a Claude Code event', async () => {
  const { fileEvent, skillLoaded } = await import('../opencode/index.js');
  // The fields of an execute.after event of OpenCode 2.6.7.
  const done = { sessionID: 'ses_1', agent: 'build', messageID: 'msg_1', id: 'call_1', status: 'completed', result: { output: 'ok', content: [] } };
  assert.deepEqual(fileEvent({ ...done, tool: 'write', input: { path: 'notes.md', content: 'x' } }, '/work'),
    { hook_event_name: 'PostToolUse', session_id: 'ses_1', cwd: '/work', tool_input: { file_path: 'notes.md' } });
  assert.deepEqual(fileEvent({ ...done, tool: 'edit', input: { path: '/work/notes.md', oldString: 'a', newString: 'b', replaceAll: true } }, '/work'),
    { hook_event_name: 'PostToolUse', session_id: 'ses_1', cwd: '/work', tool_input: { file_path: '/work/notes.md', old_string: 'a', new_string: 'b' } });
  // A model of the GPT family gets the patch tool in place of write and edit. The patch names the files.
  assert.deepEqual(fileEvent({ ...done, tool: 'patch', input: { patchText: '*** Begin Patch\n*** End Patch\n' } }, '/work'),
    { hook_event_name: 'PostToolUse', session_id: 'ses_1', cwd: '/work', tool_name: 'apply_patch', tool_input: { command: '*** Begin Patch\n*** End Patch\n' } });
  const none = [
    { ...done, tool: 'patch', status: 'error', input: { patchText: 'x' } },
    { ...done, tool: 'patch', input: { patchText: 7 } },
    { ...done, tool: 'patch', input: { path: 'notes.md' } },
    { ...done, tool: 'write', status: 'error', input: { path: 'notes.md' } },
    { ...done, tool: 'write', input: { path: 'notes.txt' } },
    { ...done, tool: 'read', input: { path: 'notes.md' } },
    { ...done, tool: 'shell', input: { command: 'cat notes.md' } },
    { ...done, tool: 'write', input: { path: 7 } },
    { ...done, tool: 'write' },
  ];
  for (const event of none) {
    assert.equal(fileEvent(event, '/work'), null, JSON.stringify(event));
  }
  const skill = (input, extra = {}) => skillLoaded({ ...done, tool: 'skill', input, ...extra });
  assert.equal(skill({ id: 'cyber-simple-english' }), true);
  assert.equal(skill({ id: 'team:cyber-simple-english' }), true);
  assert.equal(skill({ id: 'other-cyber-simple-english' }), false);
  assert.equal(skill({ id: 'opencode' }), false);
  assert.equal(skill({ id: 'cyber-simple-english' }, { status: 'error' }), false);
  assert.equal(skill({ id: 'cyber-simple-english' }, { tool: 'read' }), false);
  assert.equal(skill(undefined), false);
});

test('the OpenCode plugin checks a Markdown file only in a session where the skill tool loaded the skill', async () => {
  const plugin = (await import('../opencode/index.js')).default;
  assert.deepEqual(Object.keys(plugin), ['id', 'setup']);
  assert.equal(plugin.id, 'cyber-simple-english');
  const home = fs.mkdtempSync(path.join(os.tmpdir(), 'cse-home-'));
  const directory = fs.mkdtempSync(path.join(os.tmpdir(), 'cse-'));
  const file = path.join(directory, 'runbook.md');
  fs.writeFileSync(file, 'Then remediate the host.\n');
  const hooks = {};
  const hook = async (name, callback) => { hooks[name] = callback; };
  await plugin.setup({ location: { directory }, skill: { transform: async () => {} }, session: { hook }, tool: { hook } });
  assert.deepEqual(Object.keys(hooks), ['context', 'execute.after']);
  const saved = { HOME: process.env.HOME, PATH: process.env.PATH };
  // The plugin keeps the session marks below the home directory.
  process.env.HOME = home;
  const run = async (sessionID, tool, input, status = 'completed') => {
    const event = { sessionID, tool, input, status, result: { output: 'ok', content: [{ type: 'text', text: 'ok' }] } };
    assert.equal(await hooks['execute.after'](event), undefined);
    return event.result.content;
  };
  const ok = [{ type: 'text', text: 'ok' }];
  const mark = (sessionID) => path.join(home, '.local', 'state', 'cyber-simple-english', 'sessions', sessionID);
  try {
    // No skill load: the check is off.
    assert.deepEqual(await run('ses_a', 'write', { path: 'runbook.md' }), ok);
    assert.deepEqual(await run('ses_a', 'skill', { id: 'opencode' }), ok);
    assert.equal(fs.existsSync(mark('ses_a')), false);
    assert.deepEqual(await run('ses_a', 'skill', { id: 'cyber-simple-english' }, 'error'), ok);
    assert.equal(fs.existsSync(mark('ses_a')), false);
    // The skill load makes the mark, and adds no text to its own result.
    assert.deepEqual(await run('ses_a', 'skill', { id: 'cyber-simple-english' }), ok);
    assert.equal(fs.readFileSync(mark('ses_a'), 'utf8'), '');
    const written = await run('ses_a', 'write', { path: 'runbook.md' });
    assert.deepEqual(written[0], ok[0]);
    assert.match(written[1].text, /^cyber-simple-english: runbook\.md has 0 STE violations and 1 cyber term\(s\) to replace\.\n {2}cyber term: remediate/);
    assert.ok(written[1].text.endsWith('The agent corrects these findings only in the text that the agent wrote.'), written[1].text);
    // After an edit, the report covers only the new text, and it names a removed protected item.
    fs.writeFileSync(file, 'Then remediate the host.\n\nThe check might fail.\n');
    const edited = await run('ses_a', 'edit', { path: file, oldString: 'Read port 443.', newString: 'The check might fail.' });
    assert.match(edited[1].text, /^cyber-simple-english: the new text in runbook\.md has 1 STE violations and 0 cyber term\(s\) to replace\.\n {2}line 3, banned_modal: might\n/);
    assert.ok(!edited[1].text.includes('remediate'), edited[1].text);
    assert.ok(edited[1].text.includes('removed: 443'), edited[1].text);
    // After a patch, the report covers each Markdown file of the patch, and only the text that the patch adds.
    fs.writeFileSync(path.join(directory, 'new.md'), 'Then remediate the host.\n');
    fs.writeFileSync(path.join(directory, 'tool.py'), 'Then remediate the host.\n');
    const patchText = ['*** Begin Patch', '*** Add File: new.md', '+Then remediate the host.', '*** Add File: tool.py', '+Then remediate the host.',
      '*** Update File: runbook.md', '@@', '-Read port 443.', '+The check might fail.', '*** End Patch', ''].join('\n');
    const patched = await run('ses_a', 'patch', { patchText });
    assert.deepEqual(patched[0], ok[0]);
    assert.match(patched[1].text, /^cyber-simple-english: new\.md has 0 STE violations and 1 cyber term\(s\) to replace\.\n {2}cyber term: remediate/);
    assert.match(patched[1].text, /\ncyber-simple-english: the new text in runbook\.md has 1 STE violations and 0 cyber term\(s\) to replace\.\n {2}line 3, banned_modal: might\n/);
    assert.ok(!patched[1].text.includes('tool.py') && patched[1].text.includes('removed: 443'), patched[1].text);
    assert.ok(patched[1].text.endsWith('If the edit was not meant to remove these items, restore them.'), patched[1].text);
    assert.deepEqual(await run('ses_a', 'patch', { patchText }, 'error'), ok);
    assert.deepEqual(await run('ses_b', 'patch', { patchText }), ok);
    assert.deepEqual(await run('ses_a', 'patch', { patchText: 'no patch' }), ok);
    // A tool that failed, another tool, another session and a result with no content list.
    assert.deepEqual(await run('ses_a', 'write', { path: 'runbook.md' }, 'error'), ok);
    assert.deepEqual(await run('ses_a', 'shell', { command: 'ls' }), ok);
    assert.deepEqual(await run('ses_b', 'write', { path: 'runbook.md' }), ok);
    const text = { sessionID: 'ses_a', tool: 'write', input: { path: 'runbook.md' }, status: 'completed', result: { content: 'ok' } };
    await hooks['execute.after'](text);
    assert.deepEqual(text.result.content[0], ok[0]);
    assert.equal(text.result.content.length, 2);
    // The variable works as in the other agents.
    process.env.CYBER_SIMPLE_ENGLISH_CHECKS = 'off';
    assert.deepEqual(await run('ses_a', 'write', { path: 'runbook.md' }), ok);
    process.env.CYBER_SIMPLE_ENGLISH_CHECKS = 'on';
    assert.equal((await run('ses_b', 'write', { path: 'runbook.md' })).length, 2);
    delete process.env.CYBER_SIMPLE_ENGLISH_CHECKS;
    // The plugin stays quiet: an event with no result, a session ID that is no file name, and a system with no python3.
    assert.equal(await hooks['execute.after']({ sessionID: 'ses_a', tool: 'write', input: { path: 'runbook.md' }, status: 'completed' }), undefined);
    assert.equal(await hooks['execute.after']({ tool: 'skill', input: { id: 'cyber-simple-english' }, status: 'completed' }), undefined);
    assert.deepEqual(await run('../ses_a', 'skill', { id: 'cyber-simple-english' }), ok);
    assert.deepEqual(fs.readdirSync(path.dirname(mark('x'))), ['ses_a']);
    assert.deepEqual(await run('../ses_a', 'write', { path: 'runbook.md' }), ok);
    process.env.PATH = path.join(home, 'no-such-directory');
    assert.deepEqual(await run('ses_a', 'write', { path: 'runbook.md' }), ok);
  } finally {
    Object.assign(process.env, saved);
    delete process.env.CYBER_SIMPLE_ENGLISH_CHECKS;
  }
});

test('the OpenCode plugin gives the session of a subagent the mark and the checks of the session above it', async (t) => {
  const { default: plugin, topSession } = await import('../opencode/index.js');
  const home = fs.mkdtempSync(path.join(os.tmpdir(), 'cse-home-'));
  const directory = fs.mkdtempSync(path.join(os.tmpdir(), 'cse-'));
  const saved = process.env.HOME;
  t.after(() => { process.env.HOME = saved; fs.rmSync(home, { recursive: true }); fs.rmSync(directory, { recursive: true }); });
  process.env.HOME = home;
  fs.writeFileSync(path.join(directory, 'runbook.md'), 'Then remediate the host.\n');
  // session.get() of OpenCode 2.6.7 gives the parent of a child session in parentID.
  const parents = { ses_a: null, ses_child: 'ses_a', ses_grand: 'ses_child', ses_c: null, ses_c_child: 'ses_c', ses_lost: 'ses_none' };
  const asked = [];
  const get = async ({ sessionID }) => {
    asked.push(sessionID);
    if (!(sessionID in parents)) throw new Error('no session');
    return { id: sessionID, parentID: parents[sessionID] };
  };
  const hooks = {};
  const hook = async (name, callback) => { hooks[name] = callback; };
  await plugin.setup({ location: { directory }, skill: { transform: async () => {} }, session: { hook, get }, tool: { hook } });
  assert.equal(await topSession({ session: { get } }, 'ses_a'), 'ses_a');
  assert.equal(await topSession({ session: { get } }, 'ses_grand'), 'ses_a');
  // No session data, or no data for a parent: the event keeps its own session.
  assert.equal(await topSession({ session: { get } }, 'ses_lost'), 'ses_lost');
  assert.equal(await topSession({ session: {} }, 'ses_child'), 'ses_child');
  const run = async (sessionID, tool, input) => {
    const event = { sessionID, tool, input, status: 'completed', result: { content: [{ type: 'text', text: 'ok' }] } };
    assert.equal(await hooks['execute.after'](event), undefined);
    return event.result.content.length;
  };
  const marks = () => fs.readdirSync(path.join(home, '.local', 'state', 'cyber-simple-english', 'sessions')).sort();
  assert.equal(await run('ses_child', 'write', { path: 'runbook.md' }), 1);
  await run('ses_a', 'skill', { id: 'cyber-simple-english' });
  assert.deepEqual(marks(), ['ses_a']);
  // The subagent loads no skill. The check runs, because the skill loaded in the session above it.
  assert.equal(await run('ses_child', 'write', { path: 'runbook.md' }), 2);
  assert.equal(await run('ses_grand', 'write', { path: 'runbook.md' }), 2);
  assert.equal(await run('ses_c_child', 'write', { path: 'runbook.md' }), 1);
  // A subagent that loads the skill marks the session above it.
  await run('ses_c_child', 'skill', { id: 'cyber-simple-english' });
  assert.deepEqual(marks(), ['ses_a', 'ses_c']);
  assert.equal(await run('ses_c', 'write', { path: 'runbook.md' }), 2);
  // Another tool asks for no session data.
  asked.length = 0;
  await run('ses_child', 'shell', { command: 'ls' });
  await run('ses_child', 'write', { path: 'tool.py' });
  assert.deepEqual(asked, []);
});

test('the OpenCode plugin registers the skill and adds the session text one time', async () => {
  const { default: plugin, skillInfo, addText } = await import('../opencode/index.js');
  const skill = skillInfo();
  assert.deepEqual(Object.keys(skill), ['id', 'name', 'description', 'path', 'content']);
  assert.equal(skill.id, 'cyber-simple-english');
  assert.equal(skill.path, path.join(SKILL_DIR, 'SKILL.md'));
  // The description is the whole block of the front matter, and the content is the text after the front matter.
  assert.match(skill.description, /^Writes or rewrites cybersecurity documentation and training material in\nplain English/);
  assert.ok(!skill.description.includes('license:') && !skill.description.includes('---'), skill.description);
  assert.ok(skill.content.startsWith('# Cyber Simple English\n'), skill.content.slice(0, 80));
  assert.ok(fs.readFileSync(skill.path, 'utf8').endsWith(`${skill.content}\n`));
  assert.throws(() => skillInfo(path.join(SKILL_DIR, 'no-such-file.md')));

  const text = fs.readFileSync(path.join(SKILL_DIR, '..', '..', 'rules', 'AGENTS.md'), 'utf8').trim();
  // The package.json in the root names the two parts of the plugin for "opencode plugin add".
  const manifest = JSON.parse(fs.readFileSync(path.join(SKILL_DIR, '..', '..', 'package.json'), 'utf8'));
  assert.deepEqual(manifest, { name: 'cyber-simple-english', exports: { '.': './src/opencode/index.js', './tui': './src/opencode/tui.js' } });

  const added = [];
  const hooks = {};
  const context = {
    location: { directory: os.tmpdir() },
    skill: { transform: async (callback) => callback({ add: (info) => added.push(info) }) },
    session: { hook: async (name, callback) => { hooks[name] = callback; } },
    tool: { hook: async (name, callback) => { hooks[name] = callback; } },
  };
  await plugin.setup(context);
  assert.deepEqual(added, [skill]);
  assert.deepEqual(Object.keys(hooks), ['context', 'execute.after']);
  // The system instructions of OpenCode 2.6.7 are text parts. One part has no text here.
  const event = { system: [{ type: 'text', text: 'You are OpenCode.' }, { type: 'text' }] };
  hooks.context(event);
  assert.deepEqual(event.system[2], { type: 'text', text });
  hooks.context(event);
  assert.equal(event.system.length, 3);
  // An "instructions" entry loaded the text, inside a longer part: the plugin adds nothing.
  const loaded = [{ type: 'text', text: `Instructions from: rules/AGENTS.md\n${text}\n\nToday's date` }];
  addText(loaded, text);
  assert.equal(loaded.length, 1);
  // An event with no system instructions breaks nothing.
  assert.equal(hooks.context({}), undefined);

  // One registration that fails does not stop the others, and setup() does not fail.
  const fail = async () => { throw new Error('no such API'); };
  const names = async (change) => {
    const registered = [];
    const record = async (name) => { registered.push(name); };
    const partial = { location: context.location, skill: { transform: async () => { registered.push('skill'); } }, session: { hook: record }, tool: { hook: record }, ...change };
    assert.equal(await plugin.setup(partial), undefined);
    return registered;
  };
  assert.deepEqual(await names({}), ['skill', 'context', 'execute.after']);
  assert.deepEqual(await names({ skill: { transform: fail } }), ['context', 'execute.after']);
  assert.deepEqual(await names({ skill: undefined }), ['context', 'execute.after']);
  assert.deepEqual(await names({ session: { hook: fail } }), ['skill', 'execute.after']);
  assert.deepEqual(await names({ tool: { hook: () => { throw new Error('no such API'); } } }), ['skill', 'context']);
});

test('the OpenCode plugin shows the message of the reply check in the terminal UI', async () => {
  const { default: plugin, finalReply } = await import('../opencode/tui.js');
  assert.deepEqual(Object.keys(plugin), ['id', 'setup']);
  // The messages of a session of OpenCode 2.6.7: the last one marks the end of the turn.
  const messages = (text) => [
    { type: 'user', text: 'Write a note.' },
    { type: 'assistant', content: [{ type: 'text', text: 'Great question!' }, { type: 'tool', name: 'write' }] },
    { type: 'assistant', content: [{ type: 'reasoning', text: '**think**' }, { type: 'text', text }, { type: 'text', text: 'Done.' }] },
    { type: 'idle', outcome: 'succeeded' },
  ];
  assert.equal(finalReply(messages('I wrote out.md.')), 'I wrote out.md.\nDone.');
  assert.equal(finalReply([{ type: 'user', text: 'x' }]), '');
  assert.equal(finalReply([{ type: 'assistant', content: [{ type: 'tool', name: 'write' }] }]), '');
  assert.equal(finalReply(undefined), '');
  // Only the messages after the last user message count. A turn with no reply gets no text of an earlier turn.
  const next = { type: 'user', text: 'Stop.' };
  assert.equal(finalReply([...messages('Great question!'), next, { type: 'idle', outcome: 'succeeded' }]), '');
  assert.equal(finalReply([...messages('Great question!'), next, { type: 'assistant', content: [{ type: 'tool', name: 'read' }] }]), '');
  assert.equal(finalReply([...messages('Great question!'), next, { type: 'assistant', content: [{ type: 'text', text: 'I stopped.' }] }]), 'I stopped.');

  const home = fs.mkdtempSync(path.join(os.tmpdir(), 'cse-home-'));
  const saved = { HOME: process.env.HOME, PATH: process.env.PATH };
  process.env.HOME = home;
  const toasts = [];
  const handlers = {};
  const sessions = { ses_a: messages('Great question! I wrote out.md.'), ses_b: messages('I wrote out.md.'), ses_child: messages('Great question! I wrote sub.md.') };
  const context = {
    data: {
      on: (name, callback) => { handlers[name] = callback; return 'stop'; },
      session: {
        message: { sync: async (id) => { if (!sessions[id]) throw new Error('no session'); }, list: (id) => sessions[id] },
        // The session data of OpenCode 2.6.7: the session of a subagent has a parentID.
        get: (id) => (id === 'ses_child' ? { id, parentID: 'ses_a' } : { id }),
      },
    },
    ui: { toast: { show: (toast) => toasts.push(toast) } },
  };
  // setup() returns the function that stops the listener, so OpenCode can unload the plugin.
  assert.equal(plugin.setup(context), 'stop');
  assert.deepEqual(Object.keys(handlers), ['session.execution.succeeded']);
  const end = (sessionID) => handlers['session.execution.succeeded']({ type: 'session.execution.succeeded', data: { sessionID } });
  try {
    // No skill load in the session: the check is off.
    assert.equal(await end('ses_a'), undefined);
    assert.deepEqual(toasts, []);
    recordSession(path.join(home, '.local', 'state', 'cyber-simple-english'), { session_id: 'ses_a' });
    recordSession(path.join(home, '.local', 'state', 'cyber-simple-english'), { session_id: 'ses_b' });
    await end('ses_a');
    assert.equal(toasts.length, 1);
    assert.equal(toasts[0].message, 'cyber-simple-english reply check: a filler opener. Replies use prose or a list, ASCII punctuation, and no headers, bold, tables, or filler.');
    // A clean reply, a session that the terminal UI cannot read, an event with no data, and a system with no python3.
    await end('ses_b');
    await end('ses_c');
    assert.equal(await handlers['session.execution.succeeded']({}), undefined);
    process.env.CYBER_SIMPLE_ENGLISH_CHECKS = 'off';
    await end('ses_a');
    // The final message of a subagent goes to the agent that started it. The user gets no message for it.
    process.env.CYBER_SIMPLE_ENGLISH_CHECKS = 'on';
    await end('ses_child');
    assert.equal(toasts.length, 1);
    await end('ses_b');
    await end('ses_a');
    assert.equal(toasts.length, 2);
    toasts.pop();
    delete process.env.CYBER_SIMPLE_ENGLISH_CHECKS;
    process.env.PATH = path.join(home, 'no-such-directory');
    await end('ses_a');
    assert.equal(toasts.length, 1);
  } finally {
    Object.assign(process.env, saved);
    delete process.env.CYBER_SIMPLE_ENGLISH_CHECKS;
  }
});

test('main() finds the skill under PLUGIN_ROOT (Codex)', () => {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'cse-hook-'));
  const dir = path.join(root, 'skills', 'cyber-simple-english');
  fs.mkdirSync(dir, { recursive: true });
  fs.writeFileSync(path.join(dir, 'SKILL.md'), 'x');
  const r = runHook([], { PLUGIN_ROOT: root });
  assert.equal(r.status, 0);
  assert.ok(r.stdout.includes(`it reads two files in ${dir}:`), r.stdout);
});

test('main() prints nothing for Codex when no candidate holds the skill', () => {
  // Copy the script somewhere with no skills/ nearby, so the repository
  // layout cannot rescue it, then point the plugin root at an empty tree.
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'cse-main-'));
  const script = path.join(dir, 'a', 'b', 'hook.js');
  fs.mkdirSync(path.dirname(script), { recursive: true });
  fs.copyFileSync(SCRIPT, script);
  const r = spawnSync(process.execPath, [script], { env: { ...process.env, PLUGIN_ROOT: fs.mkdtempSync(path.join(os.tmpdir(), 'cse-hook-')), CLAUDE_PLUGIN_ROOT: '' }, encoding: 'utf8' });
  assert.equal(r.status, 0);
  assert.equal(r.stdout, '');
});
