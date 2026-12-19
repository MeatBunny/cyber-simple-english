import json, os, pathlib, subprocess, sys, tempfile
HERE = pathlib.Path(__file__).resolve().parent
HOOK = HERE / "lint_hook.py"
ACTIVATE = HERE / "cyber-simple-english-activate.js"
CLEAN = {
    "CLAUDE_CONFIG_DIR": "/nonexistent/claude-config",
    "CLAUDE_PLUGIN_DATA": "",
    "CYBER_SIMPLE_ENGLISH_CHECKS": "on",
    "CYBER_SIMPLE_ENGLISH_LINT_EXCLUDE": "",
    "CYBER_SIMPLE_ENGLISH_STRICT": "",
}
SLOP = "You should simply leverage the robust tool, making it seamless.\n"

def run(event, env=None):
    r = subprocess.run([sys.executable, str(HOOK)], input=json.dumps(event), capture_output=True, text=True,
                       env={**os.environ, **CLEAN, **(env or {})})
    return r.returncode, r.stdout, r.stderr

def write_slop(directory, name="notes.md"):
    path = pathlib.Path(directory, name)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(SLOP, encoding="utf-8")
    return str(path)

def post(path, **event):
    return {"hook_event_name": "PostToolUse", "tool_name": "Write", "tool_input": {"file_path": path}, **event}

def test_post_tool_use_flags_a_slop_markdown_file():
    with tempfile.TemporaryDirectory() as d:
        code, out, err = run(post(write_slop(d)))
    assert code == 2 and "STE violations" in err, (code, err)

def test_post_tool_use_prints_the_offending_text_and_line_number():
    with tempfile.TemporaryDirectory() as d:
        path = pathlib.Path(d, "notes.md")
        path.write_text("# Title\n\nYou should check this. It has been done.\n", encoding="utf-8")
        code, out, err = run(post(str(path)))
        strict = run(post(str(path)), env={"CYBER_SIMPLE_ENGLISH_STRICT": "1"})[2]
    assert code == 2, (code, err)
    assert "line 3, banned_modal: should" in err, err
    assert "perfect_tense" not in err, err
    assert "line 3, perfect_tense: has been" in strict, strict

def test_post_tool_use_names_the_cyber_terms_to_replace():
    with tempfile.TemporaryDirectory() as d:
        path = pathlib.Path(d, "runbook.md")
        path.write_text("Isolate the host in the EDR console. Then remediate the vulnerability.\n", encoding="utf-8")
        code, out, err = run(post(str(path)))
    assert code == 2 and "0 STE violations and 1 cyber term(s)" in err, (code, err)
    assert "cyber term: remediate -> name the action" in err, err
    assert "EDR" not in err, err  # a standard abbreviation needs no expansion

def test_post_tool_use_ignores_clean_file_and_non_markdown():
    with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False) as f:
        f.write("Run the migration. Then restart the service.\n"); path = f.name
    assert run({"hook_event_name": "PostToolUse", "tool_input": {"file_path": path}})[0] == 0
    assert run({"hook_event_name": "PostToolUse", "tool_input": {"file_path": "/tmp/x.py"}})[0] == 0

def test_post_tool_use_skips_the_claude_config_dir():
    with tempfile.TemporaryDirectory() as d:
        path = write_slop(pathlib.Path(d, "projects", "repo", "memory"), "MEMORY.md")
        assert run(post(path))[0] == 2, "a memory file outside any config dir still lints"
        assert run(post(path), env={"CLAUDE_CONFIG_DIR": d})[0] == 0

def test_post_tool_use_skips_a_dot_claude_directory():
    with tempfile.TemporaryDirectory() as d:
        assert run(post(write_slop(pathlib.Path(d, ".claude", "agent-memory", "reviewer"), "MEMORY.md")))[0] == 0

def test_post_tool_use_honours_the_exclude_globs():
    with tempfile.TemporaryDirectory() as d:
        path = write_slop(d)
        assert run(post(path))[0] == 2
        globs = os.pathsep.join(["~/no-such-file.md", f"{d}/*.md"])
        assert run(post(path), env={"CYBER_SIMPLE_ENGLISH_LINT_EXCLUDE": globs})[0] == 0

def test_post_tool_use_resolves_a_relative_path_against_the_event_cwd():
    with tempfile.TemporaryDirectory() as d:
        write_slop(d)
        assert run(post("notes.md", cwd=d))[0] == 2

def test_post_tool_use_lints_a_path_that_escapes_a_dot_claude_directory():
    with tempfile.TemporaryDirectory() as d:
        write_slop(d)
        pathlib.Path(d, ".claude").mkdir()
        assert run(post(str(pathlib.Path(d, ".claude", "..", "notes.md"))))[0] == 2

def test_post_tool_use_skips_a_symlink_into_a_dot_claude_directory():
    with tempfile.TemporaryDirectory() as d:
        link = pathlib.Path(d, "notes.md")
        link.symlink_to(write_slop(pathlib.Path(d, ".claude"), "MEMORY.md"))
        assert run(post(str(link)))[0] == 0

def test_post_tool_use_skips_a_symlinked_dot_claude_directory():
    with tempfile.TemporaryDirectory() as d:
        write_slop(pathlib.Path(d, "dotfiles"), "MEMORY.md")
        pathlib.Path(d, ".claude").symlink_to(pathlib.Path(d, "dotfiles"))
        assert run(post(str(pathlib.Path(d, ".claude", "MEMORY.md"))))[0] == 0

def test_post_tool_use_matches_a_glob_through_a_symlinked_directory():
    with tempfile.TemporaryDirectory() as d:
        write_slop(pathlib.Path(d, "store"))
        pathlib.Path(d, "notes").symlink_to(pathlib.Path(d, "store"))
        path = str(pathlib.Path(d, "notes", "notes.md"))
        assert run(post(path))[0] == 2
        assert run(post(path), env={"CYBER_SIMPLE_ENGLISH_LINT_EXCLUDE": f"{d}/notes/*"})[0] == 0

def test_stop_flags_slop_reply_and_never_blocks():
    long = "Great question! " + "This is a robust sentence. " * 7 + "I hope this helps!"
    code, out, err = run({"hook_event_name": "Stop", "last_assistant_message": long})
    assert code == 0 and "systemMessage" in out, (code, out)
    msg = json.loads(out)["systemMessage"]
    assert "opener" in msg and "closer" in msg and "slop" in msg, msg

def test_stop_does_not_count_sentences():
    """The reply register has no sentence cap. Length alone is not a defect."""
    reply = " ".join(f"The step {i} runs." for i in range(20))
    code, out, err = run({"hook_event_name": "Stop", "last_assistant_message": reply})
    assert code == 0 and out.strip() == "", (code, out)

def test_stop_is_silent_on_a_good_reply():
    code, out, err = run({"hook_event_name": "Stop", "last_assistant_message": "The build failed because the disk was full. Free 2 GB and run it again."})
    assert code == 0 and out.strip() == "", (code, out)

def test_post_tool_use_flags_a_dash_in_a_heading_and_allows_a_colon():
    with tempfile.TemporaryDirectory() as d:
        good = pathlib.Path(d, "good.md")
        good.write_text("## Phase 1: Setup\n\nRun the scan for 5-10 seconds.\n", encoding="utf-8")
        assert run(post(str(good)))[0] == 0
        for heading in ("## Phase 1 \u2014 Setup", "## Phase 1 -- Setup"):
            bad = pathlib.Path(d, "bad.md")
            bad.write_text(heading + "\n\nRun the scan.\n", encoding="utf-8")
            code, out, err = run(post(str(bad)))
            assert code == 2 and "line 1, em_dash:" in err, (heading, code, err)

def test_stop_allows_a_list():
    reply = "Do these steps:\n\n1. Stop the agent.\n2. Start it again."
    code, out, err = run({"hook_event_name": "Stop", "last_assistant_message": reply})
    assert code == 0 and out.strip() == "", (code, out)

def test_stop_names_a_curly_quote():
    code, out, err = run({"hook_event_name": "Stop", "last_assistant_message": "The service did not start. It\u2019s down."})
    assert code == 0 and "curly quote" in json.loads(out)["systemMessage"], (code, out)

def test_post_tool_use_allows_plain_verification_verbs_and_enforces_strict_env():
    with tempfile.TemporaryDirectory() as d:
        path = pathlib.Path(d, "lab.md")
        path.write_text("Confirm that the service starts. Check the log for errors.\n", encoding="utf-8")
        assert run(post(str(path)))[0] == 0
        code, out, err = run(post(str(path)), env={"CYBER_SIMPLE_ENGLISH_STRICT": "1"})
    assert code == 2 and "synonym_rotation: Check (check-verify)" in err, (code, err)

def test_post_tool_use_flags_verify_whether_and_shell_placeholders():
    with tempfile.TemporaryDirectory() as d:
        path = pathlib.Path(d, "steps.md")
        path.write_text(
            "Verify whether SSH listens.\n\n```bash\nssh <user>@<host> </dev/null\n```\n",
            encoding="utf-8",
        )
        code, out, err = run(post(str(path)))
    assert code == 2, (code, err)
    assert "line 1, bad_verify_phrase: Verify whether" in err, err
    assert "line 4, shell_placeholder: <user>" in err, err
    assert "line 4, shell_placeholder: <host>" in err, err

def edit(path, old, new):
    return {"hook_event_name": "PostToolUse", "tool_name": "Edit",
            "tool_input": {"file_path": path, "old_string": old, "new_string": new}}

def test_post_tool_use_flags_an_edit_that_loses_a_command():
    with tempfile.TemporaryDirectory() as d:
        path = pathlib.Path(d, "steps.md")
        path.write_text("Restart the service.\n", encoding="utf-8")
        code, out, err = run(edit(str(path), "Run `systemctl restart sshd` to restart the service.\n", "Restart the service.\n"))
        assert code == 2 and "removed: systemctl restart sshd" in err, (code, err)
        assert "If the edit was not meant to remove these items, restore them." in err, err
        assert run(edit(str(path), "Run `ls`.\n", "Restart the service.\n"),
                   env={"CYBER_SIMPLE_ENGLISH_LINT_EXCLUDE": f"{d}/*"})[0] == 0

def test_post_tool_use_is_silent_on_a_clean_edit():
    with tempfile.TemporaryDirectory() as d:
        path = pathlib.Path(d, "steps.md")
        path.write_text("Run `systemctl restart sshd` on port 22. Then read the log.\n", encoding="utf-8")
        code, out, err = run(edit(str(path), "You can run `systemctl restart sshd` on port 22.\n",
                                  "Run `systemctl restart sshd` on port 22. Then read the log.\n"))
    assert code == 0 and err == "", (code, err)

def load_skill(data, event):
    """Run the activation script as Claude Code does when the skill loads."""
    subprocess.run(["node", str(ACTIVATE), "--cyber", "1"], input=json.dumps(event), capture_output=True, text=True,
                   check=True, env={**os.environ, "CLAUDE_PLUGIN_DATA": data})

def test_the_checks_are_off_until_the_skill_loads_in_the_session():
    stop = {"hook_event_name": "Stop", "last_assistant_message": "Great question! I hope this helps!"}
    with tempfile.TemporaryDirectory() as d, tempfile.TemporaryDirectory() as data:
        path = write_slop(d)
        env = {"CYBER_SIMPLE_ENGLISH_CHECKS": "", "CLAUDE_PLUGIN_DATA": data}
        for session in ("s1", "s2"):
            assert run(post(path, session_id=session), env=env) == (0, "", ""), session
            assert run({**stop, "session_id": session}, env=env) == (0, "", ""), session
        load_skill(data, {"hook_event_name": "PostToolUse", "tool_name": "Skill", "session_id": "s1",
                          "tool_input": {"skill": "cyber-simple-english:cyber-simple-english"}})
        load_skill(data, {"hook_event_name": "PostToolUse", "tool_name": "Skill", "session_id": "s2",
                          "tool_input": {"skill": "another-skill"}})
        assert run(post(path, session_id="s1"), env=env)[0] == 2
        assert "systemMessage" in run({**stop, "session_id": "s1"}, env=env)[1]
        assert run(post(path, session_id="s2"), env=env) == (0, "", "")
        assert run({**stop, "session_id": "s2"}, env=env) == (0, "", "")
        load_skill(data, {"hook_event_name": "UserPromptExpansion", "session_id": "s2",
                          "command_name": "cyber-simple-english:cyber-simple-english"})
        assert run(post(path, session_id="s2"), env=env)[0] == 2

def test_the_checks_stay_off_and_quiet_when_the_state_cannot_be_read():
    with tempfile.TemporaryDirectory() as d, tempfile.TemporaryDirectory() as data:
        path = write_slop(d)
        pathlib.Path(data, "sessions").mkdir()
        pathlib.Path(data, "notes.md").write_text("", encoding="utf-8")
        for env in ({"CLAUDE_PLUGIN_DATA": ""}, {"CLAUDE_PLUGIN_DATA": "/nonexistent/data"}, {"CLAUDE_PLUGIN_DATA": data}):
            for session in ("s1", "../notes.md", "", None, 7):
                event = post(path, session_id=session)
                assert run(event, env={"CYBER_SIMPLE_ENGLISH_CHECKS": "", **env}) == (0, "", ""), (env, session)

def test_the_checks_variable_turns_the_checks_on_and_off():
    stop = {"hook_event_name": "Stop", "last_assistant_message": "Great question! I hope this helps!", "session_id": "s1"}
    with tempfile.TemporaryDirectory() as d, tempfile.TemporaryDirectory() as data:
        path = write_slop(d)
        pathlib.Path(data, "sessions").mkdir()
        pathlib.Path(data, "sessions", "s1").write_text("", encoding="utf-8")
        for value, code in (("on", 2), ("1", 2), ("off", 0), ("0", 0), ("", 2)):
            env = {"CYBER_SIMPLE_ENGLISH_CHECKS": value, "CLAUDE_PLUGIN_DATA": data}
            assert run(post(path, session_id="s1"), env=env)[0] == code, value
            assert ("systemMessage" in run(stop, env=env)[1]) == (code == 2), value
        on = {"CYBER_SIMPLE_ENGLISH_CHECKS": "on", "CLAUDE_PLUGIN_DATA": ""}
        assert run(post(path), env=on)[0] == 2 and "systemMessage" in run(stop, env=on)[1]
        assert run(post(path), env={**on, "CYBER_SIMPLE_ENGLISH_LINT_EXCLUDE": "*"})[0] == 0

def test_garbage_stdin_exits_zero():
    r = subprocess.run([sys.executable, str(HOOK)], input="not json", capture_output=True, text=True)
    assert r.returncode == 0

if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn(); print("ok", name)
