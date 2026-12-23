import json, os, pathlib, subprocess, sys, tempfile, time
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
    with tempfile.TemporaryDirectory() as d:
        path = pathlib.Path(d, "clean.md")
        path.write_text("Run the migration. Then restart the service.\n", encoding="utf-8")
        assert run({"hook_event_name": "PostToolUse", "tool_input": {"file_path": str(path)}})[0] == 0
    assert run({"hook_event_name": "PostToolUse", "tool_input": {"file_path": "/tmp/x.py"}})[0] == 0

def test_post_tool_use_skips_the_claude_config_dir():
    with tempfile.TemporaryDirectory() as d:
        path = write_slop(pathlib.Path(d, "projects", "repo", "memory"), "MEMORY.md")
        assert run(post(path))[0] == 2, "a memory file outside any config dir still lints"
        assert run(post(path), env={"CLAUDE_CONFIG_DIR": d})[0] == 0

def test_post_tool_use_skips_a_dot_claude_directory():
    with tempfile.TemporaryDirectory() as d:
        assert run(post(write_slop(pathlib.Path(d, ".claude", "agent-memory", "reviewer"), "MEMORY.md")))[0] == 0

def test_post_tool_use_skips_the_directories_where_the_other_agents_keep_their_own_markdown():
    """Gemini CLI and Antigravity keep plans and memory below ~/.gemini, and Copilot CLI keeps plans below ~/.copilot."""
    with tempfile.TemporaryDirectory() as d:
        assert run(post(write_slop(pathlib.Path(d, ".gemini", "tmp", "work", "memory"), "MEMORY.md"))) == (0, "", "")
        assert run(post(write_slop(pathlib.Path(d, ".gemini", "antigravity-cli", "brain", "c1"), "walkthrough.md"))) == (0, "", "")
        assert run(post(write_slop(pathlib.Path(d, ".copilot", "session-state", "s1"), "plan.md"))) == (0, "", "")
        # No source shows that an agent writes its own Markdown in these directories.
        for directory in (".codex", ".agents", ".config/opencode", "gemini", "copilot"):
            assert run(post(write_slop(pathlib.Path(d, directory), "notes.md")))[0] == 2, directory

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

def test_stop_names_a_table_outside_a_code_block():
    table = "| Port | Use |\n|---|---|\n| 22 | SSH |\n"
    code, out, err = run({"hook_event_name": "Stop", "last_assistant_message": "The ports are in this table.\n\n" + table})
    assert code == 0 and "1 table(s)" in json.loads(out)["systemMessage"], (code, out)
    code, out, err = run({"hook_event_name": "Stop", "last_assistant_message": "The file holds this text.\n\n```\n" + table + "```\n"})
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

OLD = "You should stop the old service.\n\nThen remediate the host.\n\n"

def edited(directory, new, **tool_input):
    """The hook result for an Edit that put `new` between two older paragraphs, which the linter flags."""
    path = pathlib.Path(directory, "notes.md")
    path.write_text(OLD + new + "\nIt is robust.\n", encoding="utf-8")
    event = edit(str(path), "Old text.\n", new)
    event["tool_input"].update(tool_input)
    return run(event)

def test_an_edit_reports_only_the_lines_that_it_wrote():
    with tempfile.TemporaryDirectory() as d:
        assert run(post(write_slop(d, "whole.md")))[0] == 2
        assert edited(d, "Run the scan. Then read the log.\n") == (0, "", "")
        code, out, err = edited(d, "Run the scan.\nYou should simply read the log.\n")
        assert code == 2 and "the new text in notes.md has 2 STE violations and 0 cyber term(s)" in err, (code, err)
        assert "line 6, banned_modal: should" in err and "line 6, slop_word: simply" in err, err
        assert "line 1" not in err and "line 8" not in err and "remediate" not in err, err
        code, out, err = edited(d, "Then remediate the server.\n")
        assert code == 2 and "has 0 STE violations and 1 cyber term(s)" in err and "cyber term: remediate" in err, (code, err)
        assert edited(d, "```\nremediate --host should\n```\n") == (0, "", "")
        assert edited(d, "") == (0, "", "") and edited(d, "\n") == (0, "", "")

def test_a_multi_edit_and_a_replace_all_report_each_place_of_the_new_text():
    with tempfile.TemporaryDirectory() as d:
        path = pathlib.Path(d, "notes.md")
        path.write_text(OLD + "You might wait.\n\nRun it.\n\nYou might wait.\n", encoding="utf-8")
        event = edit(str(path), "Wait.\n", "You might wait.\n")
        event["tool_input"]["replace_all"] = True
        code, out, err = run(event)
        assert code == 2 and "line 5, banned_modal: might" in err and "line 9, banned_modal: might" in err, (code, err)
        assert "line 1" not in err, err
        multi = {"hook_event_name": "PostToolUse", "tool_name": "MultiEdit", "tool_input": {"file_path": str(path), "edits": [
            {"old_string": "Start it.\n", "new_string": "Run it.\n"}, {"old_string": "Wait.\n", "new_string": "You might wait.\n"}]}}
        code, out, err = run(multi)
        assert code == 2 and "has 2 STE violations" in err and "line 1" not in err, (code, err)

def test_an_edit_does_not_report_the_lines_that_it_repeats_from_the_old_text():
    """An Edit repeats older lines in old_string and new_string to make the place unique."""
    before, after = "## Restart\n\nYou should simply stop the old service.\n", "\nIt could be robust.\n"
    old = before + "Then look at the log.\n" + after
    with tempfile.TemporaryDirectory() as d:
        path = pathlib.Path(d, "notes.md")
        path.write_text("Intro.\n\n" + before + "Then read the log.\n" + after, encoding="utf-8")
        assert run(edit(str(path), old, before + "Then read the log.\n" + after)) == (0, "", "")
        path.write_text("Intro.\n\n" + before + "You might read the log.\n" + after, encoding="utf-8")
        code, out, err = run(edit(str(path), old, before + "You might read the log.\n" + after))
    assert code == 2 and "has 1 STE violations" in err and "line 6, banned_modal: might" in err, (code, err)

def test_an_edit_does_not_report_the_older_line_above_a_new_text_that_starts_with_a_newline():
    with tempfile.TemporaryDirectory() as d:
        path = pathlib.Path(d, "notes.md")
        path.write_text("You should stop the old service.\n\nRun the scan.\n\n## Next\n", encoding="utf-8")
        assert run(edit(str(path), "\n\n## Next", "\n\nRun the scan.\n\n## Next")) == (0, "", "")
        path.write_text("You should stop the old service\nYou might run the scan.\n\n", encoding="utf-8")
        code, out, err = run(edit(str(path), " and wait.", "\nYou might run the scan.\n\n"))
    assert code == 2 and "has 1 STE violations" in err and "line 2, banned_modal: might" in err, (code, err)

def test_an_edit_reports_a_finding_that_it_causes_on_another_line():
    older = ("The agent reads each file of the project and then makes a list of the hosts that the file names and\n"
             "sends that list to the server with one request for each host that the list holds at that time.\n\n")
    start = "The service reads the configuration file and then starts each worker in the order of the list and\n"
    new = "writes one log entry for each worker and for each task that the worker gets from the queue of the host.\n"
    with tempfile.TemporaryDirectory() as d:
        path = pathlib.Path(d, "notes.md")
        path.write_text(older + start + new, encoding="utf-8")
        code, out, err = run(edit(str(path), "writes a log.\n", new))
        assert code == 2 and "has 1 STE violations" in err and "line 4, sentence_over_limit: The service reads" in err, (code, err)
        path.write_text("Check the log.\n\nOld text here.\n\nVerify the port.\n", encoding="utf-8")
        event = edit(str(path), "Read the log.", "Check the log.")
        assert run(event) == (0, "", "")
        code, out, err = run(event, env={"CYBER_SIMPLE_ENGLISH_STRICT": "1"})
    assert code == 2 and "has 1 STE violations" in err and "line 5, synonym_rotation: Verify (check-verify)" in err, (code, err)

def test_an_edit_gets_the_report_on_the_whole_file_when_the_file_does_not_hold_its_text():
    """Another hook can change the file after the edit, for example a formatter."""
    with tempfile.TemporaryDirectory() as d:
        path = pathlib.Path(d, "notes.md")
        path.write_text(OLD + "You  might simply wait.\n", encoding="utf-8")
        code, out, err = run(edit(str(path), "Wait.\n", "You might simply wait.\n"))
    assert code == 2 and "cyber-simple-english: notes.md has 3 STE violations and 1 cyber term(s)" in err, (code, err)

def test_a_replace_all_in_a_large_file_ends_before_the_hook_timeout():
    with tempfile.TemporaryDirectory() as d:
        path = pathlib.Path(d, "notes.md")
        path.write_text(OLD + "Run the scan now.\n" * 90000 + "You might run the scan.\n", encoding="utf-8")
        event = edit(str(path), "probe", "scan")
        event["tool_input"]["replace_all"] = True
        start = time.monotonic()
        code, out, err = run(event)
        seconds = time.monotonic() - start
    assert code == 2 and "has 1 STE violations" in err and "line 90005, banned_modal: might" in err, (code, err)
    assert seconds < 10, f"{seconds:.0f} seconds, and the hook timeout in plugin.json is 10 seconds"

def test_the_report_does_not_order_a_rewrite_of_the_file():
    with tempfile.TemporaryDirectory() as d:
        code, out, err = run(post(write_slop(d)))
    assert "cyber-simple-english: notes.md has" in err, err
    assert err.rstrip().endswith("The listed text does not follow the Cyber Simple English rules."
                                 " The agent corrects these findings only in the text that the agent wrote."), err
    assert "Fix these hits" not in err, err

def patch(body, **event):
    """A PostToolUse event as Codex sends it for apply_patch: the patch is in tool_input.command."""
    return {"hook_event_name": "PostToolUse", "tool_name": "apply_patch",
            "tool_input": {"command": f"*** Begin Patch\n{body}*** End Patch\n"}, **event}

def context(result, name="PostToolUse"):
    """The report as Codex and Gemini CLI read it: additionalContext on stdout, exit status 0, nothing on stderr."""
    code, out, err = result
    assert code == 0 and err == "", (code, err)
    if not out:
        return ""
    output = json.loads(out)
    assert list(output) == ["hookSpecificOutput"] and output["hookSpecificOutput"]["hookEventName"] == name, out
    return output["hookSpecificOutput"]["additionalContext"]

def test_a_codex_patch_that_adds_a_file_gets_the_report_on_the_whole_file():
    with tempfile.TemporaryDirectory() as d:
        write_slop(d)
        text = context(run(patch("*** Add File: notes.md\n+" + SLOP, cwd=d)))
        absolute = context(run(patch(f"*** Add File: {d}/notes.md\n+" + SLOP)))
        strict = context(run(patch("*** Add File: notes.md\n+" + SLOP, cwd=d), env={"CYBER_SIMPLE_ENGLISH_STRICT": "1"}))
        pathlib.Path(d, "notes.md").write_text("It has been done.\n", encoding="utf-8")
        assert context(run(patch("*** Add File: notes.md\n+It has been done.\n", cwd=d))) == ""
        tense = context(run(patch("*** Add File: notes.md\n+It has been done.\n", cwd=d), env={"CYBER_SIMPLE_ENGLISH_STRICT": "1"}))
    assert text.startswith("cyber-simple-english: notes.md has ") and "line 1, banned_modal: should" in text, text
    assert text.endswith("The listed text does not follow the Cyber Simple English rules."
                         " The agent corrects these findings only in the text that the agent wrote."), text
    assert absolute == text == strict and "line 1, perfect_tense: has been" in tense, (absolute, strict, tense)

def test_a_codex_patch_that_adds_lines_reports_only_those_lines():
    with tempfile.TemporaryDirectory() as d:
        path = pathlib.Path(d, "notes.md")
        path.write_text(OLD + "Run the scan.\nYou should simply read the log.\n\nIt is robust.\n", encoding="utf-8")
        text = context(run(patch("*** Update File: notes.md\n@@\n Then remediate the host.\n \n+Run the scan.\n"
                                 "+You should simply read the log.\n \n It is robust.\n", cwd=d)))
        assert text.startswith("cyber-simple-english: the new text in notes.md has 2 STE violations and 0 cyber term(s)"), text
        assert "line 6, banned_modal: should" in text and "line 6, slop_word: simply" in text, text
        assert "line 1" not in text and "line 8" not in text and "remediate" not in text, text
        path.write_text(OLD + "Run the scan.\n", encoding="utf-8")
        assert run(patch("*** Update File: notes.md\n@@\n Then remediate the host.\n \n+Run the scan.\n", cwd=d)) == (0, "", "")

def test_a_codex_patch_that_changes_one_line_reports_only_that_line():
    with tempfile.TemporaryDirectory() as d:
        path = pathlib.Path(d, "notes.md")
        path.write_text(OLD + "You might wait.\n\nIt is robust.\n\nThen you could stop.\n", encoding="utf-8")
        text = context(run(patch("*** Update File: notes.md\n@@ You should stop the old service.\n Then remediate the host.\n \n"
                                 "-Wait.\n+You might wait.\n \n It is robust.\n \n-Then stop.\n+Then you could stop.\n", cwd=d)))
    assert "has 2 STE violations and 0 cyber term(s)" in text, text
    assert "line 5, banned_modal: might" in text and "line 9, banned_modal: could" in text, text
    assert "line 1" not in text and "robust" not in text and "remediate" not in text, text

def test_a_codex_patch_names_the_protected_items_that_it_removed():
    with tempfile.TemporaryDirectory() as d:
        pathlib.Path(d, "steps.md").write_text("Read the log on port 22.\nRestart the service.\n", encoding="utf-8")
        text = context(run(patch("*** Update File: steps.md\n@@\n Read the log on port 22.\n"
                                 "-Run `systemctl restart sshd` to restart the service.\n+Restart the service.\n", cwd=d)))
    assert text.startswith("cyber-simple-english: the edit removed 1 protected item(s) from steps.md."), text
    assert "removed: systemctl restart sshd" in text and "removed: 22" not in text, text

def test_a_codex_patch_for_several_files_gets_a_report_on_each_markdown_file():
    with tempfile.TemporaryDirectory() as d:
        write_slop(d, "a.md")
        write_slop(d, "tool.py")
        write_slop(d, "gone.md")
        write_slop(d, "old.md")
        pathlib.Path(d, "b.md").write_text("Run the scan.\nThen remediate the host.\n", encoding="utf-8")
        pathlib.Path(d, "moved.md").write_text("You might wait.\n", encoding="utf-8")
        text = context(run(patch("*** Add File: a.md\n+" + SLOP + "*** Update File: tool.py\n@@\n-x\n+" + SLOP
                                 + "*** Delete File: gone.md\n*** Update File: b.md\n@@\n Run the scan.\n+Then remediate the host.\n"
                                 "*** End of File\n*** Update File: old.md\n*** Move to: moved.md\n@@\n-Wait.\n+You might wait.\n", cwd=d)))
    assert "cyber-simple-english: a.md has" in text and "the new text in b.md has 0 STE violations and 1 cyber term(s)" in text, text
    assert "the new text in moved.md has 1 STE violations" in text, text
    assert "tool.py" not in text and "gone.md" not in text and "old.md" not in text, text
    assert text.count("The agent corrects these findings only in the text that the agent wrote.") == 3, text

def test_a_codex_patch_gets_no_report_for_other_files_and_excluded_paths():
    with tempfile.TemporaryDirectory() as d:
        write_slop(d, "tool.py")
        write_slop(d)
        write_slop(pathlib.Path(d, ".claude"), "MEMORY.md")
        assert run(patch("*** Add File: tool.py\n+" + SLOP, cwd=d)) == (0, "", "")
        assert run(patch("*** Add File: .claude/MEMORY.md\n+" + SLOP, cwd=d)) == (0, "", "")
        assert run(patch("*** Add File: notes.md\n+" + SLOP, cwd=d), env={"CYBER_SIMPLE_ENGLISH_LINT_EXCLUDE": f"{d}/*"}) == (0, "", "")
        assert run(patch("*** Add File: missing.md\n+" + SLOP, cwd=d)) == (0, "", "")
        assert run(patch("*** Update File: notes.md\n*** Move to: notes.md\n", cwd=d)) == (0, "", "")
        assert run(patch("*** Delete File: notes.md\n", cwd=d)) == (0, "", "")

def test_a_codex_report_stays_below_the_limit_of_a_hook_message():
    """Codex cuts a hook message at about 2,500 tokens."""
    with tempfile.TemporaryDirectory() as d:
        body = ""
        for n in range(40):
            pathlib.Path(d, f"{n}.md").write_text(SLOP * 20, encoding="utf-8")
            body += f"*** Add File: {n}.md\n" + ("+" + SLOP) * 20
        code, out, err = run(patch(body, cwd=d))
        text = context((code, out, err))
    assert len(out) < 7000 and "cyber-simple-english: 0.md has" in text and "39.md" not in text, len(out)
    assert text.endswith("\nThe report stops here, because it is too long for one hook message."
                         "\nThe listed text does not follow the Cyber Simple English rules."
                         " The agent corrects these findings only in the text that the agent wrote."), text[-300:]

def test_a_report_that_stops_leaves_no_header_without_an_item():
    """The cut is after a whole item. A header of a file or of the removed items never stands alone before the stop notice."""
    removed = "*** Update File: {0}.md\n-Read port {0}.\n+Read the port.\n"
    with tempfile.TemporaryDirectory() as d:
        for n in range(100, 140):
            pathlib.Path(d, f"{n}.md").write_text("Read the port.\n", encoding="utf-8")
        whole = context(run(patch("".join(removed.format(n) for n in range(100, 110)), cwd=d))).split("\n")
        assert len(whole) == 30 and whole[1] == "  removed: 100" and len(whole[0]) > len(whole[1]) + len(whole[2]), whole[:3]
        # One more character in the name of the first file moves each later line by one character.
        for pad in range(len(whole[0]) + 2):
            name = "a" * pad + ".md"
            pathlib.Path(d, name).write_text("Read the port.\n", encoding="utf-8")
            body = f"*** Update File: {name}\n-Read port 9.\n+Read the port.\n" + "".join(removed.format(n) for n in range(100, 140))
            lines = context(run(patch(body, cwd=d))).split("\n")
            stop = lines.index("The report stops here, because it is too long for one hook message.")
            assert len("\n".join(lines)) <= 6000 and stop == len(lines) - 2, (pad, lines[-3:])
            assert lines[stop - 1].startswith(("  removed: ", "If the edit was not meant")), (pad, lines[stop - 1])

def load_codex_skill(data, command, session="s1"):
    """Run the activation script as Codex does after a shell command. tool_response holds the output of the command."""
    output = subprocess.run(command, shell=True, capture_output=True, text=True, cwd=HERE.parent.parent)
    event = {"hook_event_name": "PostToolUse", "tool_name": "Bash", "session_id": session, "tool_input": {"command": command},
             "tool_response": output.stdout + output.stderr}
    subprocess.run(["node", str(ACTIVATE), "--skill-read"], input=json.dumps(event), capture_output=True, text=True,
                   check=True, env={**os.environ, "CLAUDE_PLUGIN_DATA": data})

def test_the_codex_file_check_is_off_until_a_command_reads_the_skill():
    with tempfile.TemporaryDirectory() as d, tempfile.TemporaryDirectory() as data:
        write_slop(d)
        event = patch("*** Add File: notes.md\n+" + SLOP, cwd=d, session_id="s1")
        env = {"CYBER_SIMPLE_ENGLISH_CHECKS": "", "CLAUDE_PLUGIN_DATA": data}
        assert run(event, env=env) == (0, "", "")
        load_codex_skill(data, "cat /nonexistent/skills/cyber-simple-english/SKILL.md")
        load_codex_skill(data, "cat skills/cyber-simple-english/SKILL.md", "s2")
        assert run(event, env=env) == (0, "", "")
        load_codex_skill(data, "cd skills/cyber-simple-english && sed -n '1,80p' SKILL.md")
        assert "notes.md has" in context(run(event, env=env))
        for value, on in (("on", True), ("off", False), ("", True)):
            assert bool(context(run(event, env={**env, "CYBER_SIMPLE_ENGLISH_CHECKS": value}))) == on, value
        for value, on in (("on", True), ("off", False), ("", False)):
            other = {**event, "session_id": "s3"}
            assert bool(context(run(other, env={**env, "CYBER_SIMPLE_ENGLISH_CHECKS": value}))) == on, value

def test_the_codex_reply_check_warns_the_user_and_does_not_continue_the_turn():
    """In Codex, a "decision" field or exit status 2 on Stop starts a new turn. A systemMessage is a warning."""
    stop = {"hook_event_name": "Stop", "session_id": "s1", "turn_id": "t1", "stop_hook_active": False,
            "last_assistant_message": "Great question! I wrote out.md. I hope this helps!"}
    with tempfile.TemporaryDirectory() as data:
        env = {"CYBER_SIMPLE_ENGLISH_CHECKS": "", "CLAUDE_PLUGIN_DATA": data}
        assert run(stop, env=env) == (0, "", "")
        load_codex_skill(data, "cat skills/cyber-simple-english/SKILL.md")
        code, out, err = run(stop, env=env)
        assert code == 0 and err == "" and list(json.loads(out)) == ["systemMessage"], (code, out, err)
        assert json.loads(out)["systemMessage"].startswith("cyber-simple-english reply check: 1 slop word(s), a filler opener, a filler closer."), out
        assert run({**stop, "last_assistant_message": None}, env=env) == (0, "", "")
        assert run({**stop, "last_assistant_message": "I wrote out.md."}, env=env) == (0, "", "")

def test_a_codex_event_that_is_not_a_patch_is_quiet():
    with tempfile.TemporaryDirectory() as d:
        write_slop(d)
        for tool_input in (None, "text", 7, [], {}, {"command": None}, {"command": 7}, {"command": ["apply_patch", "x"]},
                           {"command": "not a patch"}, {"command": "*** Begin Patch\n*** Add File: \n*** End Patch"},
                           {"command": "*** Update File: notes.md\n@@\n+x\n*** Move to\n*** Add File"}):
            event = {"hook_event_name": "PostToolUse", "tool_name": "apply_patch", "tool_input": tool_input, "cwd": d}
            assert run(event) == (0, "", ""), tool_input

def gemini(tool, tool_input, **event):
    """An AfterTool event as Gemini CLI sends it. write_file and replace have the tool_input of a Write and an Edit."""
    return {"hook_event_name": "AfterTool", "tool_name": tool, "tool_input": tool_input,
            "tool_response": {"llmContent": "ok", "returnDisplay": "ok"}, **event}

def test_a_gemini_write_of_a_new_file_gets_the_same_report_as_in_claude_code():
    with tempfile.TemporaryDirectory() as d:
        path = write_slop(d)
        text = context(run(gemini("write_file", {"file_path": path, "content": SLOP})), "AfterTool")
        relative = context(run(gemini("write_file", {"file_path": "notes.md", "content": SLOP}, cwd=d)), "AfterTool")
        claude = run(post(path))[2]
        event = gemini("write_file", {"file_path": path, "content": "It has been done.\n"})
        pathlib.Path(path).write_text("It has been done.\n", encoding="utf-8")
        assert run(event) == (0, "", "")
        tense = context(run(event, env={"CYBER_SIMPLE_ENGLISH_STRICT": "1"}), "AfterTool")
    assert text.startswith("cyber-simple-english: notes.md has ") and "line 1, banned_modal: should" in text, text
    assert text.endswith("The listed text does not follow the Cyber Simple English rules."
                         " The agent corrects these findings only in the text that the agent wrote."), text
    assert relative == text and claude == text + "\n" and "line 1, perfect_tense: has been" in tense, (relative, claude, tense)

def test_a_gemini_replace_of_one_line_reports_only_that_line():
    with tempfile.TemporaryDirectory() as d:
        path = pathlib.Path(d, "notes.md")
        path.write_text(OLD + "You might wait.\n\nIt is robust.\n", encoding="utf-8")
        edit = {"file_path": str(path), "instruction": "Tell the reader to wait.", "old_string": "Wait.",
                "new_string": "You might wait.", "allow_multiple": False}
        text = context(run(gemini("replace", edit)), "AfterTool")
        path.write_text(OLD + "Wait for the scan.\n\nIt is robust.\n", encoding="utf-8")
        assert run(gemini("replace", {**edit, "new_string": "Wait for the scan."})) == (0, "", "")
        # Gemini CLI runs the hook after a tool that failed too. The file then holds only older text.
        path.write_text(OLD + "It is robust.\n", encoding="utf-8")
        error = {"llmContent": "Failed to edit.", "error": {"message": "0 occurrences found for old_string", "type": "edit_no_occurrence_found"}}
        assert "notes.md has" in context(run(gemini("replace", edit)), "AfterTool")
        assert run(gemini("replace", edit, tool_response=error)) == (0, "", "")
    assert text.startswith("cyber-simple-english: the new text in notes.md has 1 STE violations and 0 cyber term(s)"), text
    assert "line 5, banned_modal: might" in text, text
    assert "line 1" not in text and "robust" not in text and "remediate" not in text, text

def test_a_gemini_replace_names_the_protected_items_that_it_removed():
    with tempfile.TemporaryDirectory() as d:
        path = pathlib.Path(d, "steps.md")
        path.write_text("Read the log on port 22.\nRestart the service.\n", encoding="utf-8")
        text = context(run(gemini("replace", {"file_path": str(path), "instruction": "Shorten the step.",
                                              "old_string": "Run `systemctl restart sshd` to restart the service.",
                                              "new_string": "Restart the service."})), "AfterTool")
    assert text.startswith("cyber-simple-english: the edit removed 1 protected item(s) from steps.md."), text
    assert "removed: systemctl restart sshd" in text and "removed: 22" not in text, text

def test_a_gemini_event_gets_no_report_for_other_files_and_excluded_paths():
    with tempfile.TemporaryDirectory() as d:
        write = lambda path: gemini("write_file", {"file_path": path, "content": SLOP}, cwd=d)
        assert run(write(write_slop(d, "tool.py"))) == (0, "", "")
        assert run(write(write_slop(pathlib.Path(d, ".claude"), "MEMORY.md"))) == (0, "", "")
        assert run(write(write_slop(pathlib.Path(d, ".gemini", "tmp", "work", "s1", "plans"), "plan.md"))) == (0, "", "")
        assert run(write(write_slop(d)), env={"CYBER_SIMPLE_ENGLISH_LINT_EXCLUDE": f"{d}/*"}) == (0, "", "")
        assert run(write("missing.md")) == (0, "", "")
        for tool_input in (None, "text", 7, [], {}, {"content": SLOP}, {"file_path": None}, {"file_path": 7},
                           {"file_path": "notes.md", "new_string": 7}):
            event = {"hook_event_name": "AfterTool", "tool_name": "write_file", "tool_input": tool_input, "cwd": d}
            assert run(event) == (0, "", ""), tool_input

def load_gemini_skill(data, name, session="s1", script=ACTIVATE, **event):
    """Run the activation script as Gemini CLI does after an activate_skill call."""
    event = {"hook_event_name": "AfterTool", "tool_name": "activate_skill", "session_id": session, "tool_input": {"name": name},
             "tool_response": {"llmContent": "<activated_skill>"}, **event}
    subprocess.run(["node", str(script), "--skill-activated"], input=json.dumps(event), capture_output=True, text=True,
                   check=True, env={**os.environ, "CLAUDE_PLUGIN_DATA": data})

def test_the_gemini_file_check_is_off_until_the_agent_activates_the_skill():
    with tempfile.TemporaryDirectory() as d, tempfile.TemporaryDirectory() as data:
        event = gemini("write_file", {"file_path": write_slop(d), "content": SLOP}, session_id="s1")
        env = {"CYBER_SIMPLE_ENGLISH_CHECKS": "", "CLAUDE_PLUGIN_DATA": data}
        assert run(event, env=env) == (0, "", "")
        load_gemini_skill(data, "skill-creator")
        load_gemini_skill(data, "cyber-simple-english", "s2")
        load_gemini_skill(data, "cyber-simple-english", tool_response={"error": {"message": "The skill is disabled."}})
        assert run(event, env=env) == (0, "", "")
        load_gemini_skill(data, "cyber-simple-english")
        assert "notes.md has" in context(run(event, env=env), "AfterTool")
        for value, on in (("on", True), ("off", False), ("", True)):
            assert bool(context(run(event, env={**env, "CYBER_SIMPLE_ENGLISH_CHECKS": value}), "AfterTool")) == on, value
        for value, on in (("on", True), ("off", False), ("", False)):
            other = {**event, "session_id": "s3"}
            assert bool(context(run(other, env={**env, "CYBER_SIMPLE_ENGLISH_CHECKS": value}), "AfterTool")) == on, value

def test_the_gemini_extension_holds_each_file_that_its_hooks_read():
    with tempfile.TemporaryDirectory() as d, tempfile.TemporaryDirectory() as data:
        extension = pathlib.Path(d, "extension")
        subprocess.run(["sh", str(HERE.parent.parent / "tools" / "gemini-extension.sh"), str(extension)], check=True)
        path = pathlib.Path(d, "runbook.md")
        # Only evals/slop.tsv holds "tapestry", and only the term table holds "remediate".
        path.write_text("It is a tapestry of tools.\nThen remediate the host.\n", encoding="utf-8")
        load_gemini_skill(data, "cyber-simple-english", script=extension / "src" / "hooks" / "cyber-simple-english-activate.js")
        event = gemini("write_file", {"file_path": str(path)}, session_id="s1")
        r = subprocess.run([sys.executable, str(extension / "src" / "hooks" / "lint_hook.py")], input=json.dumps(event),
                           capture_output=True, text=True, env={**os.environ, **CLEAN, "CYBER_SIMPLE_ENGLISH_CHECKS": "", "CLAUDE_PLUGIN_DATA": data})
        text = context((r.returncode, r.stdout, r.stderr), "AfterTool")
    assert "line 1, slop_word: tapestry" in text and "cyber term: remediate" in text, text

def test_the_gemini_reply_check_warns_the_user_and_does_not_retry_the_turn():
    """In Gemini CLI, a "decision" field or exit status 2 on AfterAgent starts a retry turn. A systemMessage is a message to the user."""
    after = {"hook_event_name": "AfterAgent", "session_id": "s1", "prompt": "Write a note.", "stop_hook_active": False,
             "prompt_response": "Great question! I wrote out.md. I hope this helps!"}
    with tempfile.TemporaryDirectory() as data:
        env = {"CYBER_SIMPLE_ENGLISH_CHECKS": "", "CLAUDE_PLUGIN_DATA": data}
        assert run(after, env=env) == (0, "", "")
        load_gemini_skill(data, "cyber-simple-english")
        code, out, err = run(after, env=env)
        assert code == 0 and err == "" and list(json.loads(out)) == ["systemMessage"], (code, out, err)
        claude = run({"hook_event_name": "Stop", "session_id": "s1", "last_assistant_message": after["prompt_response"]}, env=env)
        assert out == claude[1] and "1 slop word(s), a filler opener, a filler closer." in out, (out, claude)
        assert run({**after, "prompt_response": None}, env=env) == (0, "", "")
        assert run({**after, "prompt_response": "I wrote out.md."}, env=env) == (0, "", "")
        assert run(after, env={**env, "CYBER_SIMPLE_ENGLISH_CHECKS": "off"}) == (0, "", "")
        assert "systemMessage" in run({**after, "session_id": "s2"}, env={**env, "CYBER_SIMPLE_ENGLISH_CHECKS": "on"})[1]

def copilot(tool, args, **event):
    """A postToolUse event as Copilot CLI sends it. create and edit have their own argument names."""
    return {"sessionId": "s1", "timestamp": 1704614400000, "cwd": "/", "toolName": tool, "toolArgs": args,
            "toolResult": {"resultType": "success", "textResultForLlm": "ok"}, **event}

def copilot_context(result):
    """The report as Copilot CLI reads it: additionalContext at the top level, exit status 0, nothing on stderr."""
    code, out, err = result
    assert code == 0 and err == "", (code, err)
    if not out:
        return ""
    output = json.loads(out)
    assert list(output) == ["additionalContext"], out
    return output["additionalContext"]

def test_a_copilot_create_of_a_new_file_gets_the_same_report_as_in_claude_code():
    with tempfile.TemporaryDirectory() as d:
        path = write_slop(d)
        text = copilot_context(run(copilot("create", {"path": path, "file_text": SLOP})))
        relative = copilot_context(run(copilot("create", {"path": "notes.md", "file_text": SLOP}, cwd=d)))
        claude = run(post(path))[2]
        event = copilot("create", {"path": path, "file_text": "It has been done.\n"})
        pathlib.Path(path).write_text("It has been done.\n", encoding="utf-8")
        assert run(event) == (0, "", "")
        tense = copilot_context(run(event, env={"CYBER_SIMPLE_ENGLISH_STRICT": "1"}))
    assert text.startswith("cyber-simple-english: notes.md has ") and "line 1, banned_modal: should" in text, text
    assert text.endswith("The listed text does not follow the Cyber Simple English rules."
                         " The agent corrects these findings only in the text that the agent wrote."), text
    assert relative == text and claude == text + "\n" and "line 1, perfect_tense: has been" in tense, (relative, claude, tense)

def test_a_copilot_edit_of_one_line_reports_only_that_line():
    with tempfile.TemporaryDirectory() as d:
        path = pathlib.Path(d, "notes.md")
        path.write_text(OLD + "You might wait.\n\nIt is robust.\n", encoding="utf-8")
        edit = {"path": str(path), "old_str": "Wait.", "new_str": "You might wait."}
        text = copilot_context(run(copilot("edit", edit)))
        path.write_text(OLD + "Wait for the scan.\n\nIt is robust.\n", encoding="utf-8")
        assert run(copilot("edit", {**edit, "new_str": "Wait for the scan."})) == (0, "", "")
    assert text.startswith("cyber-simple-english: the new text in notes.md has 1 STE violations and 0 cyber term(s)"), text
    assert "line 5, banned_modal: might" in text, text
    assert "line 1" not in text and "robust" not in text and "remediate" not in text, text

def test_a_copilot_edit_names_the_protected_items_that_it_removed():
    with tempfile.TemporaryDirectory() as d:
        path = pathlib.Path(d, "steps.md")
        path.write_text("Read the log on port 22.\nRestart the service.\n", encoding="utf-8")
        text = copilot_context(run(copilot("edit", {"path": str(path), "old_str": "Run `systemctl restart sshd` to restart the service.",
                                                    "new_str": "Restart the service."})))
    assert text.startswith("cyber-simple-english: the edit removed 1 protected item(s) from steps.md."), text
    assert "removed: systemctl restart sshd" in text and "removed: 22" not in text, text

def test_a_copilot_patch_gets_the_report_of_a_codex_patch():
    """Copilot CLI gives a model of the Codex family the apply_patch tool. Its argument is the patch, as plain text."""
    with tempfile.TemporaryDirectory() as d:
        path = pathlib.Path(write_slop(d))
        add = "*** Add File: notes.md\n+" + SLOP
        added = copilot_context(run(copilot("apply_patch", f"*** Begin Patch\n{add}*** End Patch\n", cwd=d)))
        assert added == context(run(patch(add, cwd=d))) and added.startswith("cyber-simple-english: notes.md has "), added
        path.write_text(OLD + "You might wait.\n\nIt is robust.\n", encoding="utf-8")
        update = "*** Update File: notes.md\n@@\n Then remediate the host.\n \n-Wait.\n+You might wait.\n \n It is robust.\n"
        text = copilot_context(run(copilot("apply_patch", f"*** Begin Patch\n{update}*** End Patch\n", cwd=d)))
        for args in (None, 7, [], {}, {"patch": add}, "*** Begin Patch\n*** Add File: tool.py\n+x = 1\n*** End Patch\n"):
            assert run(copilot("apply_patch", args, cwd=d)) == (0, "", ""), args
    assert text.startswith("cyber-simple-english: the new text in notes.md has 1 STE violations and 0 cyber term(s)"), text
    assert "line 5, banned_modal: might" in text and "line 1" not in text and "robust" not in text, text

def test_a_copilot_event_gets_no_report_for_other_files_and_excluded_paths():
    with tempfile.TemporaryDirectory() as d:
        create = lambda path: copilot("create", {"path": path, "file_text": SLOP}, cwd=d)
        assert run(create(write_slop(d, "tool.py"))) == (0, "", "")
        assert run(create(write_slop(pathlib.Path(d, ".claude"), "MEMORY.md"))) == (0, "", "")
        assert run(create(write_slop(pathlib.Path(d, ".copilot", "session-state", "s1"), "plan.md"))) == (0, "", "")
        assert run(create(write_slop(d)), env={"CYBER_SIMPLE_ENGLISH_LINT_EXCLUDE": f"{d}/*"}) == (0, "", "")
        assert run(create("missing.md")) == (0, "", "")
        assert run(copilot("view", {"path": write_slop(d)})) == (0, "", "")
        for args in (None, "text", "{", 7, [], {}, {"file_text": SLOP}, {"path": None}, {"path": 7}, {"path": "notes.md", "new_str": 7}):
            assert run(copilot("create", args, cwd=d)) == (0, "", ""), args
        assert run({"toolName": "create"}) == (0, "", "") and run({"toolName": 7, "toolArgs": {"path": write_slop(d)}}) == (0, "", "")

def load_copilot_skill(data, name, session="s1", **event):
    """Run the activation script as Copilot CLI does after a call of its skill tool."""
    event = copilot("skill", {"skill": name}, sessionId=session, **event)
    r = subprocess.run(["node", str(ACTIVATE), "--copilot-skill"], input=json.dumps(event), capture_output=True, text=True,
                       check=True, env={**os.environ, "CLAUDE_PLUGIN_DATA": data})
    assert (r.stdout, r.stderr) == ("", ""), r

def test_the_copilot_file_check_is_off_until_the_agent_loads_the_skill():
    with tempfile.TemporaryDirectory() as d, tempfile.TemporaryDirectory() as data:
        event = copilot("create", {"path": write_slop(d), "file_text": SLOP})
        env = {"CYBER_SIMPLE_ENGLISH_CHECKS": "", "CLAUDE_PLUGIN_DATA": data}
        assert run(event, env=env) == (0, "", "")
        load_copilot_skill(data, "skill-creator")
        load_copilot_skill(data, "cyber-simple-english", "s2")
        load_copilot_skill(data, "cyber-simple-english", toolName="view")
        assert run(event, env=env) == (0, "", "")
        load_copilot_skill(data, "cyber-simple-english")
        assert "notes.md has" in copilot_context(run(event, env=env))
        for value, on in (("on", True), ("off", False), ("", True)):
            assert bool(copilot_context(run(event, env={**env, "CYBER_SIMPLE_ENGLISH_CHECKS": value}))) == on, value
        for value, on in (("on", True), ("off", False), ("", False)):
            other = {**event, "sessionId": "s3"}
            assert bool(copilot_context(run(other, env={**env, "CYBER_SIMPLE_ENGLISH_CHECKS": value}))) == on, value
        assert run(event, env={**env, "CLAUDE_PLUGIN_DATA": ""}) == (0, "", "")

def agy(tool, args, **event):
    """A PostToolUse event as Antigravity sends it. A subagent has its own conversationId."""
    return {"hookEventName": "PostToolUse", "conversationId": "s1", "rootConversationId": "s1", "cwd": "/", "stepIdx": 6,
            "toolCall": {"id": "c1", "name": tool, "args": args}, "result": "Created file.", "error": "", **event}

def agy_report(result, before="Created file.\n\n"):
    """The report as Antigravity reads it: overwriteResult holds the result of the tool, then the report. Exit status 0, nothing on stderr."""
    code, out, err = result
    assert code == 0 and err == "", (code, err)
    if not out:
        return ""
    output = json.loads(out)
    assert list(output) == ["overwriteResult"] and output["overwriteResult"].startswith(before), out
    return output["overwriteResult"][len(before):]

def test_an_antigravity_write_of_a_new_file_gets_the_same_report_as_in_claude_code():
    with tempfile.TemporaryDirectory() as d:
        path = write_slop(d)
        text = agy_report(run(agy("write_file", {"Path": path, "Content": SLOP})))
        relative = agy_report(run(agy("write_file", {"Path": "notes.md", "Content": SLOP, "Overwrite": True}, cwd=d)))
        claude = run(post(path))[2]
        # A tool with no text result gets the report alone. Without the result of the tool, the hook cannot keep it.
        assert agy_report(run(agy("write_file", {"Path": path, "Content": SLOP}, result="")), "") == text
        assert run({k: v for k, v in agy("write_file", {"Path": path, "Content": SLOP}).items() if k != "result"}) == (0, "", "")
        event = agy("write_file", {"Path": path, "Content": "It has been done.\n"})
        pathlib.Path(path).write_text("It has been done.\n", encoding="utf-8")
        assert run(event) == (0, "", "")
        tense = agy_report(run(event, env={"CYBER_SIMPLE_ENGLISH_STRICT": "1"}))
    assert text.startswith("cyber-simple-english: notes.md has ") and "line 1, banned_modal: should" in text, text
    assert text.endswith("The listed text does not follow the Cyber Simple English rules."
                         " The agent corrects these findings only in the text that the agent wrote."), text
    assert relative == text and claude == text + "\n" and "line 1, perfect_tense: has been" in tense, (relative, claude, tense)

def test_an_antigravity_write_that_appends_reports_only_the_new_text():
    with tempfile.TemporaryDirectory() as d:
        path = pathlib.Path(d, "notes.md")
        path.write_text(OLD + "You might wait.\n", encoding="utf-8")
        text = agy_report(run(agy("write_file", {"Path": str(path), "Content": "You might wait.\n", "Append": True})))
    assert text.startswith("cyber-simple-english: the new text in notes.md has 1 STE violations and 0 cyber term(s)"), text
    assert "line 5, banned_modal: might" in text and "line 1" not in text and "remediate" not in text, text

def test_an_antigravity_edit_of_one_line_reports_only_that_line():
    with tempfile.TemporaryDirectory() as d:
        path = pathlib.Path(d, "notes.md")
        path.write_text(OLD + "You might wait.\n\nIt is robust.\n", encoding="utf-8")
        edit = {"Path": str(path), "Target": "Wait.", "Replacement": "You might wait."}
        text = agy_report(run(agy("edit_file", edit)))
        several = {"Path": str(path), "Edits": [{"Target": "Wait.", "Replacement": "You might wait."}, {"Target": "It is strong.", "Replacement": "It is robust."}]}
        both = agy_report(run(agy("edit_file", several)))
        # Antigravity runs the hook after a tool that failed too. The file then holds only older text.
        assert run(agy("edit_file", edit, result="", error="target not found")) == (0, "", "")
        path.write_text(OLD + "Wait for the scan.\n\nIt is robust.\n", encoding="utf-8")
        assert run(agy("edit_file", {**edit, "Replacement": "Wait for the scan."})) == (0, "", "")
    assert text.startswith("cyber-simple-english: the new text in notes.md has 1 STE violations and 0 cyber term(s)"), text
    assert "line 5, banned_modal: might" in text, text
    assert "line 1" not in text and "robust" not in text and "remediate" not in text, text
    assert "line 5, banned_modal: might" in both and "line 7, slop_word: robust" in both and "line 1" not in both, both

def test_an_antigravity_edit_names_the_protected_items_that_it_removed():
    with tempfile.TemporaryDirectory() as d:
        path = pathlib.Path(d, "steps.md")
        path.write_text("Read the log on port 22.\nRestart the service.\n", encoding="utf-8")
        text = agy_report(run(agy("edit_file", {"Path": str(path), "Target": "Run `systemctl restart sshd` to restart the service.",
                                                "Replacement": "Restart the service."})))
    assert text.startswith("cyber-simple-english: the edit removed 1 protected item(s) from steps.md."), text
    assert "removed: systemctl restart sshd" in text and "removed: 22" not in text, text

def test_an_antigravity_event_gets_no_report_for_other_files_and_excluded_paths():
    with tempfile.TemporaryDirectory() as d:
        write = lambda path: agy("write_file", {"Path": path, "Content": SLOP}, cwd=d)
        assert run(write(write_slop(d, "tool.py"))) == (0, "", "")
        assert run(write(write_slop(pathlib.Path(d, ".claude"), "MEMORY.md"))) == (0, "", "")
        assert run(write(write_slop(pathlib.Path(d, ".gemini", "antigravity-cli", "brain", "c1"), "implementation_plan.md"))) == (0, "", "")
        assert run(write(write_slop(d)), env={"CYBER_SIMPLE_ENGLISH_LINT_EXCLUDE": f"{d}/*"}) == (0, "", "")
        assert run(write("missing.md")) == (0, "", "")
        assert run(agy("read_file", {"Path": write_slop(d)})) == (0, "", "")
        for args in (None, "text", "{", 7, [], {}, {"Content": SLOP}, {"Path": None}, {"Path": 7}):
            for tool in ("write_file", "edit_file"):
                assert run(agy(tool, args, cwd=d)) == (0, "", ""), (tool, args)
        for edits in (7, [7], [{"Target": "x", "Replacement": 7}]):
            assert run(agy("edit_file", {"Path": "notes.md", "Edits": edits}, cwd=d)) == (0, "", ""), edits
        for event in ({"toolCall": None}, {"toolCall": 7}, {"toolCall": {"name": "write_file"}}, {"toolCall": {"name": 7, "args": {"Path": write_slop(d)}}}):
            assert run(event) == (0, "", ""), event

def load_agy_skill(data, path, session="s1", **event):
    """Run the activation script as Antigravity does after a read_file call."""
    event = agy("read_file", {"Path": path}, conversationId=session, rootConversationId=session, **event)
    r = subprocess.run(["node", str(ACTIVATE), "--antigravity-skill"], input=json.dumps(event), capture_output=True, text=True,
                       check=True, env={**os.environ, "CLAUDE_PLUGIN_DATA": data})
    assert (r.stdout, r.stderr) == ("", ""), r

def test_the_antigravity_file_check_is_off_until_the_agent_reads_the_skill():
    skill = "/home/u/.gemini/config/plugins/cyber-simple-english/skills/cyber-simple-english/SKILL.md"
    with tempfile.TemporaryDirectory() as d, tempfile.TemporaryDirectory() as data:
        event = agy("write_file", {"Path": write_slop(d), "Content": SLOP})
        env = {"CYBER_SIMPLE_ENGLISH_CHECKS": "", "CLAUDE_PLUGIN_DATA": data}
        assert run(event, env=env) == (0, "", "")
        load_agy_skill(data, "/home/u/.gemini/config/plugins/cyber-simple-english/README.md")
        load_agy_skill(data, "/home/u/.gemini/config/skills/skill-creator/SKILL.md")
        load_agy_skill(data, skill, "s2")
        load_agy_skill(data, skill, result="", error="file does not exist")
        assert run(event, env=env) == (0, "", "")
        load_agy_skill(data, skill)
        assert "notes.md has" in agy_report(run(event, env=env))
        # The mark of the top-level conversation covers the write of a subagent.
        assert "notes.md has" in agy_report(run({**event, "conversationId": "sub1"}, env=env))
        for value, on in (("on", True), ("off", False), ("", True)):
            assert bool(agy_report(run(event, env={**env, "CYBER_SIMPLE_ENGLISH_CHECKS": value}))) == on, value
        for value, on in (("on", True), ("off", False), ("", False)):
            other = {**event, "conversationId": "s3", "rootConversationId": "s3"}
            assert bool(agy_report(run(other, env={**env, "CYBER_SIMPLE_ENGLISH_CHECKS": value}))) == on, value
        assert run(event, env={**env, "CLAUDE_PLUGIN_DATA": ""}) == (0, "", "")

def test_garbage_stdin_exits_zero():
    r = subprocess.run([sys.executable, str(HOOK)], input="not json", capture_output=True, text=True)
    assert r.returncode == 0

if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn(); print("ok", name)
