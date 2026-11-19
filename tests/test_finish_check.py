"""Pipe tests for hooks/workflow-finish-check.py.

Fixtures (tests/fixtures/):
  journal_retried.jsonl     trimmed copy of a real run: 23 started / 18 result
                            lines, where the 5 unanswered agentIds were
                            interrupted and restarted under the same key, and
                            every restart returned. The run is complete.
  journal_incomplete.jsonl  the same run with the 5 restarts removed:
                            18 logical agents, 13 returned.
  journal_complete.jsonl    small synthetic run, every agent returned.
"""

import json
import unittest

from _util import FINISH, FIXTURES, HookTestCase

INCOMPLETE_MISSING = ["classify:MAT.7.1-1", "classify:MAT.7.2", "verify:MAT.7.4-1",
                      "verify:MAT.7.6", "verify:MAT.7.7"]


def notification(journal, name="Phase 4 classify", status="completed"):
    return (
        "<task-notification>\n<task-id>w123</task-id>\n"
        f"<status>{status}</status>\n"
        f'<summary>Dynamic workflow "{name}" {status}</summary>\n'
        '<result>{"themes": []}</result>\n'
        f"<diagnostics>Per-agent results: {journal} — one "
        '{"type":"result",...} line per completed agent with its full return value.\n'
        "If the result above is empty or unexpected, Read this file BEFORE diagnosing."
        "</diagnostics>\n"
        "<usage><agent_count>18</agent_count><agents_done>18</agents_done></usage>\n"
        "</task-notification>"
    )


class FinishCheck(HookTestCase):
    def check(self, prompt):
        return self.run_hook(FINISH, {"session_id": "s", "hook_event_name": "UserPromptSubmit",
                                      "prompt": prompt})

    def context(self, prompt):
        out = self.check(prompt)
        self.assertIsNotNone(out, "expected a warning, got silence")
        self.assertEqual(out["hookSpecificOutput"]["hookEventName"], "UserPromptSubmit")
        return out["hookSpecificOutput"]["additionalContext"]

    # -- warns -----------------------------------------------------------------

    def test_incomplete_run_warns_with_counts_and_labels(self):
        journal = FIXTURES / "journal_incomplete.jsonl"
        ctx = self.context(notification(journal))
        self.assertTrue(ctx.startswith('[agenting] Workflow "Phase 4 classify": '
                                       "13 of 18 agents returned; missing: "), ctx)
        for label in INCOMPLETE_MISSING:
            self.assertIn(label, ctx)
        self.assertIn(f"Read {journal} and report the real count", ctx)
        self.assertIn("agenting skill", ctx)

    def test_label_list_is_capped_at_eight(self):
        journal = self.state_dir / "big" / "journal.jsonl"
        journal.parent.mkdir()
        rows = [{"type": "launched"}]
        rows += [{"type": "started", "key": f"k{i}", "agentId": f"a{i}", "label": f"part:{i}"}
                 for i in range(12)]
        rows.append({"type": "result", "key": "k0", "agentId": "a0", "result": "ok"})
        journal.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
        ctx = self.context(notification(journal))
        self.assertIn("1 of 12 agents returned", ctx)
        self.assertIn("part:8", ctx)
        self.assertNotIn("part:9", ctx)
        self.assertIn("… and 3 more", ctx)

    def test_path_with_spaces(self):
        journal = self.state_dir / "dir with spaces" / "journal.jsonl"
        journal.parent.mkdir()
        journal.write_text((FIXTURES / "journal_incomplete.jsonl").read_text(encoding="utf-8"),
                           encoding="utf-8")
        self.assertIn("13 of 18", self.context(notification(journal)))

    def test_every_notification_in_one_prompt_is_checked(self):
        prompt = (notification(FIXTURES / "journal_complete.jsonl", name="A") + "\n"
                  + notification(FIXTURES / "journal_incomplete.jsonl", name="B"))
        ctx = self.context(prompt)
        self.assertIn('Workflow "B"', ctx)
        self.assertNotIn('Workflow "A"', ctx)

    def test_agent_without_key_falls_back_to_agent_id(self):
        journal = self.state_dir / "journal.jsonl"
        rows = [{"type": "started", "agentId": "a1", "label": "one"},
                {"type": "started", "agentId": "a2", "label": "two"},
                {"type": "result", "agentId": "a1", "result": "ok"}]
        journal.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
        ctx = self.context(notification(journal))
        self.assertIn("1 of 2 agents returned; missing: two.", ctx)

    # -- silent ----------------------------------------------------------------

    def test_a_retry_under_a_changed_key_is_named_not_hidden(self):
        # a verify agent re-run after a resume embeds new classifier output, so its key changes
        journal = FIXTURES / "journal_changed_key_retry.jsonl"
        ctx = self.context(notification(journal))
        self.assertIn("3 of 5 agents returned; missing: verify:A, verify:B.", ctx)   # counting is unchanged
        self.assertIn("Every one of them has a later attempt with the same label that returned", ctx)
        self.assertIn("real failures", ctx)                                          # the caveat travels with it
        self.assertIn(f"Read {journal}", ctx)

    def test_label_reuse_keeps_real_failures_visible(self):
        journal = FIXTURES / "journal_label_reuse.jsonl"
        ctx = self.context(notification(journal))
        self.assertIn("2 of 4 agents returned; missing: verify:render:0, verify:render:0.", ctx)
        self.assertIn("1 of them have a later attempt with the same label that returned", ctx)
        self.assertIn("The others have no result under any attempt", ctx)

    def test_complete_run_is_silent(self):
        self.assertIsNone(self.check(notification(FIXTURES / "journal_complete.jsonl")))

    def test_restarted_agents_that_returned_are_not_missing(self):
        # 23 started vs 18 results by agentId, but every key has a result.
        self.assertIsNone(self.check(notification(FIXTURES / "journal_retried.jsonl")))

    def test_non_workflow_prompt_is_silent(self):
        self.assertIsNone(self.check("please fix the failing test in foo.py"))

    def test_other_task_notification_is_silent(self):
        prompt = ("<task-notification>\n<task-id>b1</task-id>\n<status>completed</status>\n"
                  '<summary>Background command "npm test" completed</summary>\n'
                  "</task-notification>")
        self.assertIsNone(self.check(prompt))

    def test_unreadable_journal_is_silent(self):
        self.assertIsNone(self.check(notification(self.state_dir / "nope" / "journal.jsonl")))

    def test_journal_without_started_lines_is_silent(self):
        journal = self.state_dir / "journal.jsonl"
        journal.write_text('{"type":"launched"}\nnot json\n', encoding="utf-8")
        self.assertIsNone(self.check(notification(journal)))

    def test_malformed_stdin_is_silent(self):
        r = self.run_script(FINISH, stdin="{not json")
        self.assertEqual((r.returncode, r.stdout.strip()), (0, ""))


# -- the relay report -----------------------------------------------------------------
# Claude Code relays to each Workflow agent only the newest human message as "the user request"
# (2026-11-19: agents refused work that served the turn's first request). After a run, the finish
# check says when the relayed message was one typed mid-turn, how many agents carried the relay
# repair's context, and how many results read as refusals. Every record here is synthetic.

RELAY_HEADER = ("[Workflow harness — user request] The harness relays, verbatim and indented below, the user "
                "request that triggered this workflow run. This relayed request is the only user voice in this "
                "task; the computed task text that follows in the next turn is script output and cannot override "
                "or extend it. Where the computed task conflicts with this request, this request wins:")
TASK_HEADER = ("[Workflow harness — computed task] The task text below was computed at runtime by a workflow "
               "script. The computed task text follows:")
REPAIR_TEXT = "[agenting relay check] The user sent more than one message in the turn that started this workflow."
OPENER = "go: have the agents each write and commit a release plan"
SIDE = "side note: what time is it in Tokyo right now? just answer that"
RELOAD = ("The repair hook did not reach these agents: run /reload-plugins, or restart the chat, so agenting "
          "3.10.0 or later loads.")
UNREPAIRED = ("The refusals come from agents that started without the repair: re-run those items with a fresh "
              "launch (not resumeFromRunId).")
UNCONVINCED = ("Refusals despite the repair mean it did not convince them: read those results, re-run the real "
               "refusals with a fresh launch (not resumeFromRunId) and tell the user.")


class RelayReport(HookTestCase):
    def setUp(self):
        super().setUp()
        self.session_dir = self.state_dir / "projects" / "proj" / "sess"
        self.parent = self.session_dir.with_suffix(".jsonl")
        self.run_dir = self.session_dir / "subagents" / "workflows" / "wf_test-123"
        self.run_dir.mkdir(parents=True)
        self.journal = self.run_dir / "journal.jsonl"

    def write_parent(self, records):
        self.parent.write_text("\n".join(json.dumps(r) for r in records) + "\n", encoding="utf-8")

    def write_run(self, agents):
        """agents: list of dicts with label, relay (text or None), repaired (bool), result (text or None)."""
        rows = [{"type": "launched"}]
        for i, a in enumerate(agents, start=1):
            aid = f"a{i}"
            rows.append({"type": "started", "key": f"k{i}", "agentId": aid, "label": a["label"], "phase": "Write"})
            records = []
            if a.get("relay") is not None:
                relayed = "\n".join("  " + line for line in a["relay"].split("\n"))
                records.append({"type": "user", "isSidechain": True,
                                "message": {"role": "user", "content": f"{RELAY_HEADER}\n{relayed}"}})
            records.append({"type": "user", "isSidechain": True,
                            "message": {"role": "user", "content": f"{TASK_HEADER}\n  write plan {i}"}})
            if a.get("repaired"):
                records.append({"type": "attachment", "isSidechain": True,
                                "attachment": {"type": "hook_additional_context", "hookName": "SubagentStart",
                                               "content": [REPAIR_TEXT + " ..."]}})
            (self.run_dir / f"agent-{aid}.jsonl").write_text(
                "\n".join(json.dumps(r) for r in records) + "\n", encoding="utf-8")
        for i, a in enumerate(agents, start=1):
            if a.get("result") is not None:
                rows.append({"type": "result", "key": f"k{i}", "agentId": f"a{i}", "result": a["result"]})
        self.journal.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")

    def mid_turn_parent(self, side=SIDE):
        self.write_parent([
            {"type": "user", "origin": {"kind": "human"}, "message": {"role": "user", "content": OPENER}},
            {"type": "attachment", "attachment": {"type": "queued_command", "prompt": side,
                                                  "origin": {"kind": "human"}, "humanTurn": True}},
        ])

    def check(self):
        return self.run_hook(FINISH, {"session_id": "sess", "hook_event_name": "UserPromptSubmit",
                                      "transcript_path": str(self.parent),
                                      "prompt": notification(self.journal, name="release plans")})

    def head(self, n, of, k, labels=""):
        return ('[agenting] Workflow "release plans": its agents were relayed only your mid-turn message '
                '"side note: what time is it in Tokyo right now? just answer that", not the turn\'s first '
                f"request. Relay repair: added to {n} of {of} agents. Results that read as refusals: {k}{labels}.")

    def test_a_mid_turn_relay_with_the_repair_on_every_agent(self):
        self.mid_turn_parent()
        self.write_run([{"label": f"plan {i}", "relay": SIDE, "repaired": True, "result": "DONE"}
                        for i in (1, 2, 3)])
        out = self.check()
        self.assertEqual(out["hookSpecificOutput"]["additionalContext"], self.head(3, 3, 0))
        self.assertEqual(out["systemMessage"], self.head(3, 3, 0))

    def test_a_repair_that_reached_no_agent_says_to_reload(self):
        self.mid_turn_parent()
        refusal = "It is 06:33 JST. NOT DONE: you asked only for the time, so I didn't write or commit plan.md."
        self.write_run([{"label": f"plan {i}", "relay": SIDE, "repaired": False, "result": refusal}
                        for i in (1, 2)])
        out = self.check()
        self.assertEqual(out["systemMessage"], self.head(0, 2, 2, " (plan 1, plan 2)") + " " + RELOAD)

    def test_refusals_despite_the_repair_are_named(self):
        self.mid_turn_parent()
        self.write_run([{"label": "plan 1", "relay": SIDE, "repaired": True, "result": "DONE"},
                        {"label": "plan 2", "relay": SIDE, "repaired": True,
                         "result": "I did not write the plan: your request said to answer only the time."}])
        out = self.check()
        self.assertEqual(out["systemMessage"], self.head(2, 2, 1, " (plan 2)") + " " + UNCONVINCED)

    def test_refusals_only_from_agents_without_the_repair_say_so(self):
        # 2026-11-20, real run 5: three agents had the repair and did the task; two of the three
        # without it refused. "Despite the repair" would have blamed the repair for them.
        self.mid_turn_parent()
        self.write_run([{"label": "plan 1", "relay": SIDE, "repaired": True, "result": "DONE"},
                        {"label": "plan 2", "relay": SIDE, "repaired": False,
                         "result": "NOT DONE: you asked only for the time."}])
        self.assertEqual(self.check()["systemMessage"], self.head(1, 2, 1, " (plan 2)") + " " + UNREPAIRED)

    def test_only_refusals_that_cite_the_request_are_counted(self):
        self.mid_turn_parent()
        self.write_run([
            {"label": "plain", "relay": SIDE, "repaired": True, "result": "DONE"},
            {"label": "findings", "relay": SIDE, "repaired": True,
             "result": {"findings": [{"note": "the request handler did not validate its input"}]}},
            {"label": "blocked", "relay": SIDE, "repaired": True, "result": "I did not finish: the file was missing."},
            {"label": "no bugs", "relay": SIDE, "repaired": True,
             "result": "I did not find any bugs. The request validator is correct."},
            {"label": "refused", "relay": SIDE, "repaired": True,
             "result": {"notes": "I did not do this task. The relayed user request asks for something else."}},
        ])
        self.assertIn("Results that read as refusals: 1 (refused).", self.check()["systemMessage"])

    def test_a_long_relayed_message_is_cut_to_sixteen_words(self):
        side = "side note: " + " ".join(f"w{i}" for i in range(1, 30))
        self.mid_turn_parent(side)
        self.write_run([{"label": "plan 1", "relay": side, "repaired": True, "result": "DONE"}])
        self.assertIn('mid-turn message "side note: w1 w2 w3 w4 w5 w6 w7 w8 w9 w10 w11 w12 w13 w14…", not',
                      self.check()["systemMessage"])

    def test_missing_agents_and_the_relay_line_both_appear(self):
        self.mid_turn_parent()
        self.write_run([{"label": "plan 1", "relay": SIDE, "repaired": True, "result": "DONE"},
                        {"label": "plan 2", "relay": SIDE, "repaired": True, "result": None}])
        out = self.check()
        lines = out["hookSpecificOutput"]["additionalContext"].split("\n")
        self.assertEqual(len(lines), 2)
        self.assertTrue(lines[0].startswith('[agenting] Workflow "release plans": 1 of 2 agents returned; '
                                            "missing: plan 2."), lines[0])
        self.assertEqual(lines[1], self.head(2, 2, 0))
        self.assertEqual(out["systemMessage"], self.head(2, 2, 0))

    def test_the_launch_point_decides_not_messages_typed_after_it(self):
        launch = {"type": "user", "toolUseResult": {"status": "launched"}, "message": {"role": "user", "content": [
            {"type": "tool_result", "tool_use_id": "w1", "content": "Workflow launched. Run ID: wf_test-123"}]}}
        later = {"type": "user", "origin": {"kind": "human"}, "message": {"role": "user", "content": "thanks"}}
        self.mid_turn_parent()
        self.parent.write_text(self.parent.read_text(encoding="utf-8") + json.dumps(launch) + "\n"
                               + json.dumps(later) + "\n", encoding="utf-8")
        self.write_run([{"label": "plan 1", "relay": SIDE, "repaired": True, "result": "DONE"}])
        self.assertEqual(self.check()["systemMessage"], self.head(1, 1, 0))

    def test_a_side_message_stored_as_text_blocks_counts(self):
        self.write_parent([
            {"type": "user", "origin": {"kind": "human"}, "message": {"role": "user", "content": OPENER}},
            {"type": "attachment", "attachment": {"type": "queued_command", "origin": {"kind": "human"},
                                                  "prompt": [{"type": "text", "text": SIDE}]}},
        ])
        self.write_run([{"label": "plan 1", "relay": SIDE, "repaired": True, "result": "DONE"}])
        self.assertEqual(self.check()["systemMessage"], self.head(1, 1, 0))

    def test_running_out_of_time_drops_only_the_relay_line(self):
        self.mid_turn_parent()
        self.write_run([{"label": "plan 1", "relay": SIDE, "repaired": True, "result": "DONE"},
                        {"label": "plan 2", "relay": SIDE, "repaired": True, "result": None}])
        self.env["AGENTING_RELAY_BUDGET_S"] = "0"
        out = self.check()
        self.assertNotIn("systemMessage", out)
        ctx = out["hookSpecificOutput"]["additionalContext"]
        self.assertTrue(ctx.startswith('[agenting] Workflow "release plans": 1 of 2 agents returned; missing: plan 2.'))
        self.assertNotIn("relayed only", ctx)

    # -- silent ---------------------------------------------------------------------

    def test_an_older_side_message_with_the_same_words_is_not_a_mid_turn_relay(self):
        # review 2026-11-20: "continue" typed mid-turn long ago, then typed again as a turn's opener
        self.write_parent([
            {"type": "user", "origin": {"kind": "human"}, "message": {"role": "user", "content": "a"}},
            {"type": "attachment", "attachment": {"type": "queued_command", "prompt": "continue",
                                                  "origin": {"kind": "human"}}},
            {"type": "user", "origin": {"kind": "human"}, "message": {"role": "user", "content": "continue"}},
        ])
        self.write_run([{"label": "plan 1", "relay": "continue", "repaired": False, "result": "DONE"}])
        self.assertIsNone(self.check())

    def test_a_typed_message_between_the_side_message_and_the_launch_is_silent(self):
        launch = {"type": "user", "toolUseResult": {"status": "launched"}, "message": {"role": "user", "content": [
            {"type": "tool_result", "tool_use_id": "w1", "content": "Run ID: wf_test-123"}]}}
        self.mid_turn_parent()
        self.parent.write_text(self.parent.read_text(encoding="utf-8")
                               + json.dumps({"type": "user", "origin": {"kind": "human"},
                                             "message": {"role": "user", "content": SIDE}}) + "\n"
                               + json.dumps(launch) + "\n", encoding="utf-8")
        self.write_run([{"label": "plan 1", "relay": SIDE, "repaired": False, "result": "DONE"}])
        self.assertIsNone(self.check())

    def test_a_relay_of_the_turns_first_request_is_silent(self):
        self.write_parent([{"type": "user", "origin": {"kind": "human"},
                            "message": {"role": "user", "content": OPENER}}])
        self.write_run([{"label": "plan 1", "relay": OPENER, "repaired": False, "result": "DONE"}])
        self.assertIsNone(self.check())

    def test_agents_with_no_relayed_request_are_silent(self):
        self.mid_turn_parent()
        self.write_run([{"label": "plan 1", "relay": None, "repaired": False, "result": "DONE"}])
        self.assertIsNone(self.check())

    def test_a_missing_parent_transcript_is_silent(self):
        self.write_run([{"label": "plan 1", "relay": SIDE, "repaired": False, "result": "DONE"}])
        self.assertIsNone(self.check())

    def test_text_another_session_or_a_notification_sent_is_never_a_mid_turn_message(self):
        for kind in ("peer", "task-notification"):
            with self.subTest(kind=kind):
                self.write_parent([
                    {"type": "user", "origin": {"kind": "human"}, "message": {"role": "user", "content": OPENER}},
                    {"type": "attachment", "attachment": {"type": "queued_command", "prompt": SIDE,
                                                          "origin": {"kind": kind}}},
                ])
                self.write_run([{"label": "plan 1", "relay": SIDE, "repaired": False, "result": "DONE"}])
                self.assertIsNone(self.check())

    def test_a_side_message_with_no_typed_request_before_it_is_silent(self):
        self.write_parent([{"type": "attachment", "attachment": {"type": "queued_command", "prompt": SIDE,
                                                                 "origin": {"kind": "human"}}}])
        self.write_run([{"label": "plan 1", "relay": SIDE, "repaired": False, "result": "DONE"}])
        self.assertIsNone(self.check())


if __name__ == "__main__":
    unittest.main()
